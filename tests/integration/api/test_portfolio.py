"""RS-112: GET /portfolio returns what this browser's processes consume (PDR 004, ADR 0019).

The test client talks plain HTTP, where a `Secure` cookie is never sent back, so each visitor
passes the cookie in its own header, as a browser on HTTPS would.
"""

import json
from collections.abc import Callable
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from app.llm.providers.fake import FakeLLMProvider
from tests.payloads import process_payload, step_payload

OPENAPI = Path(__file__).resolve().parents[3] / "frontend" / "openapi.json"

ClientFactory = Callable[..., TestClient]


@pytest.fixture
def demo_client(make_client: ClientFactory, fake_provider: FakeLLMProvider) -> TestClient:
    return make_client(fake_provider, public_demo=True)


def _as(visitor: UUID) -> dict[str, str]:
    return {"cookie": f"apd_visitor={visitor}"}


def _process(client: TestClient, visitor: UUID | None = None, **overrides: Any) -> str:
    headers = _as(visitor) if visitor else {}
    response = client.post("/api/processes", json=process_payload(**overrides), headers=headers)
    assert response.status_code == 201, response.text
    process_id: str = response.json()["id"]
    return process_id


def _analyse(client: TestClient, process_id: str) -> str:
    response = client.post(f"/api/processes/{process_id}/analyses", json={})
    assert response.status_code == 201, response.text
    analysis_id: str = response.json()["id"]
    return analysis_id


def _portfolio(client: TestClient, visitor: UUID | None = None) -> dict[str, Any]:
    response = client.get("/api/portfolio", headers=_as(visitor) if visitor else {})
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


def _steps(minutes: str) -> list[dict[str, Any]]:
    """One step that always happens, so hours are minutes x executions / 60."""
    return [step_payload(minutes_per_execution=minutes, occurrence_rate="1")]


@pytest.mark.req("RS-112", criterion=1)
def test_the_portfolio_sums_the_latest_analysis_of_each_process(client: TestClient) -> None:
    # 400 runs of 6 minutes: 40.00 h at 18.50 = 740.00. 100 runs of 12 minutes: 20.00 h.
    known = _process(client, name="Known", steps=_steps("6"))
    unknown = _process(
        client, name="Unknown", executions_per_month=100, hourly_cost=None, steps=_steps("12")
    )
    _analyse(client, known)
    analysis_id = _analyse(client, known)
    _analyse(client, unknown)

    body = _portfolio(client)
    assert {key: body[key] for key in body if key not in {"rows", "not_analysed"}} == {
        "monthly_hours": "60.00",
        "monthly_cost": "740.00",
        "analysed_count": 2,
        "known_cost_count": 1,
    }
    assert body["rows"] == [
        {
            "process_id": known,
            "analysis_id": analysis_id,
            "name": "Known",
            "monthly_hours": "40.00",
            "monthly_cost": "740.00",
            "cost_share": "1.0000",
            "cost_unknown_reason": None,
        },
        {
            "process_id": unknown,
            "analysis_id": body["rows"][1]["analysis_id"],
            "name": "Unknown",
            "monthly_hours": "20.00",
            "monthly_cost": None,
            "cost_share": None,
            "cost_unknown_reason": "Hourly cost not set",
        },
    ]


@pytest.mark.req("RS-112", criterion=1)
def test_the_figures_come_from_the_latest_analysis_not_the_process_as_edited(
    client: TestClient,
) -> None:
    process_id = _process(client, steps=_steps("6"))
    _analyse(client, process_id)
    client.patch(f"/api/processes/{process_id}", json={"executions_per_month": 800})
    assert _portfolio(client)["monthly_hours"] == "40.00"
    _analyse(client, process_id)
    assert _portfolio(client)["monthly_hours"] == "80.00"


@pytest.mark.req("RS-112", criterion=1)
def test_shares_are_decimal_strings_that_add_up_to_one(client: TestClient) -> None:
    for name in ("A", "B", "C"):
        _analyse(client, _process(client, name=name, steps=_steps("6")))
    shares = [row["cost_share"] for row in _portfolio(client)["rows"]]
    assert shares == ["0.3334", "0.3333", "0.3333"]
    assert sum(Decimal(share) for share in shares) == 1


@pytest.mark.req("RS-112", criterion=1)
def test_a_process_with_no_analysis_is_listed_apart(client: TestClient) -> None:
    analysed = _process(client, name="Analysed")
    _analyse(client, analysed)
    waiting = _process(client, name="Waiting")
    body = _portfolio(client)
    assert body["not_analysed"] == [{"process_id": waiting, "name": "Waiting"}]
    assert [row["process_id"] for row in body["rows"]] == [analysed]


@pytest.mark.req("RS-112", criterion=1)
def test_the_portfolio_holds_only_this_visitors_processes(demo_client: TestClient) -> None:
    alice, bob = uuid4(), uuid4()
    alices = _process(demo_client, alice, name="Alice's", steps=_steps("6"))
    _analyse(demo_client, alices)
    bobs = _process(demo_client, bob, name="Bob's", steps=_steps("60"))
    _analyse(demo_client, bobs)
    _process(demo_client, bob, name="Bob's draft")

    mine = _portfolio(demo_client, alice)
    assert [row["name"] for row in mine["rows"]] == ["Alice's"]
    assert (mine["monthly_hours"], mine["not_analysed"]) == ("40.00", [])
    theirs = _portfolio(demo_client, bob)
    assert [row["name"] for row in theirs["rows"]] == ["Bob's"]
    assert [p["name"] for p in theirs["not_analysed"]] == ["Bob's draft"]


@pytest.mark.req("RS-112", criterion=1)
def test_a_new_visitor_has_an_empty_portfolio(demo_client: TestClient) -> None:
    _analyse(demo_client, _process(demo_client, uuid4()))
    assert _portfolio(demo_client) == {
        "monthly_hours": "0.00",
        "monthly_cost": None,
        "analysed_count": 0,
        "known_cost_count": 0,
        "rows": [],
        "not_analysed": [],
    }


@pytest.mark.req("RS-112", criterion=1)
def test_a_loaded_demo_counts_in_the_portfolio_of_its_visitor(demo_client: TestClient) -> None:
    visitor = uuid4()
    response = demo_client.post("/api/demo-processes/zoning-quotes", headers=_as(visitor))
    assert response.status_code == 201
    rows = _portfolio(demo_client, visitor)["rows"]
    assert [row["process_id"] for row in rows] == [response.json()["id"]]


@pytest.mark.req("RS-112", criterion=1)
def test_the_portfolio_answers_only_under_api(client: TestClient) -> None:
    assert client.get("/portfolio").status_code == 404


def _schema(document: dict[str, Any], ref: str) -> dict[str, Any]:
    schema: dict[str, Any] = document["components"]["schemas"][ref.rsplit("/", 1)[-1]]
    return schema


@pytest.mark.req("RS-112", criterion=2)
def test_openapi_describes_the_portfolio_with_no_field_from_the_llm() -> None:
    document = json.loads(OPENAPI.read_text(encoding="utf-8"))
    response = document["paths"]["/portfolio"]["get"]["responses"]["200"]
    portfolio = _schema(document, response["content"]["application/json"]["schema"]["$ref"])
    row = _schema(document, portfolio["properties"]["rows"]["items"]["$ref"])
    apart = _schema(document, portfolio["properties"]["not_analysed"]["items"]["$ref"])
    fields = set(portfolio["properties"]) | set(row["properties"]) | set(apart["properties"])
    assert fields == {
        "monthly_hours",
        "monthly_cost",
        "analysed_count",
        "known_cost_count",
        "rows",
        "not_analysed",
        "process_id",
        "analysis_id",
        "name",
        "cost_share",
        "cost_unknown_reason",
    }
