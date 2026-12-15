"""RS-110: an anonymous visitor cookie scopes the process lists on the public demo (ADR 0019).

The test client talks plain HTTP, where a `Secure` cookie is never sent back, so each test
passes the cookie in its own header, as a browser on HTTPS would.
"""

from collections.abc import Callable
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from httpx import Response
from sqlalchemy import select

from app.core.db import build_engine, session_factory
from app.llm.providers.fake import FakeLLMProvider
from app.models.persistence import ProcessORM
from app.services.template_service import catalog_files
from tests.payloads import process_payload

COOKIE = "apd_visitor"
DEMO = "zoning-quotes"
SEVEN_DAYS = 7 * 24 * 60 * 60

ClientFactory = Callable[..., TestClient]


@pytest.fixture
def demo_client(make_client: ClientFactory, fake_provider: FakeLLMProvider) -> TestClient:
    return make_client(fake_provider, public_demo=True)


def _as(visitor: UUID | str) -> dict[str, str]:
    return {"cookie": f"{COOKIE}={visitor}"}


def _set_cookie(response: Response) -> str | None:
    headers = [h for h in response.headers.get_list("set-cookie") if h.startswith(f"{COOKIE}=")]
    assert len(headers) <= 1
    return headers[0] if headers else None


def _cookie_attributes(header: str) -> tuple[str, dict[str, str]]:
    first, *rest = (part.strip() for part in header.split(";"))
    value = first.split("=", 1)[1]
    attributes = {}
    for part in rest:
        name, _, attribute = part.partition("=")
        attributes[name.lower()] = attribute
    return value, attributes


def _create(client: TestClient, visitor: UUID, **overrides: Any) -> str:
    response = client.post(
        "/api/processes", json=process_payload(**overrides), headers=_as(visitor)
    )
    assert response.status_code == 201, response.text
    process_id: str = response.json()["id"]
    return process_id


def _stored_visitor(database_url: str, process_id: str) -> UUID | None:
    engine = build_engine(database_url)
    with session_factory(engine)() as session:
        visitor = session.scalar(
            select(ProcessORM.visitor_id).where(ProcessORM.id == UUID(process_id))
        )
    engine.dispose()
    return visitor


def _listed(client: TestClient, visitor: UUID | None = None) -> set[str]:
    response = client.get("/api/processes", headers=_as(visitor) if visitor else {})
    assert response.status_code == 200
    return {process["id"] for process in response.json()}


@pytest.mark.req("RS-110", criterion=1)
@pytest.mark.parametrize("cookie", [None, "not-a-uuid", ""])
def test_a_request_without_a_valid_cookie_gets_a_new_visitor_cookie(
    demo_client: TestClient, cookie: str | None
) -> None:
    headers = {} if cookie is None else {"cookie": f"{COOKIE}={cookie}"}
    header = _set_cookie(demo_client.get("/api/processes", headers=headers))
    assert header is not None
    value, attributes = _cookie_attributes(header)
    assert UUID(value).version == 4
    assert attributes == {
        "httponly": "",
        "secure": "",
        "samesite": "lax",
        "path": "/api",
        "max-age": str(SEVEN_DAYS),
    }


@pytest.mark.req("RS-110", criterion=1)
def test_each_new_visitor_gets_a_different_id(demo_client: TestClient) -> None:
    first = _set_cookie(demo_client.get("/api/meta"))
    second = _set_cookie(demo_client.get("/api/meta"))
    assert first is not None and second is not None
    assert _cookie_attributes(first)[0] != _cookie_attributes(second)[0]


@pytest.mark.req("RS-110", criterion=1)
def test_a_request_with_a_valid_cookie_keeps_it(demo_client: TestClient) -> None:
    assert _set_cookie(demo_client.get("/api/processes", headers=_as(uuid4()))) is None


@pytest.mark.req("RS-110", criterion=2)
def test_a_created_process_carries_the_visitor(demo_client: TestClient, database_url: str) -> None:
    visitor = uuid4()
    assert _stored_visitor(database_url, _create(demo_client, visitor)) == visitor


@pytest.mark.req("RS-110", criterion=2)
def test_a_loaded_demo_carries_the_visitor(demo_client: TestClient, database_url: str) -> None:
    visitor = uuid4()
    response = demo_client.post(f"/api/demo-processes/{DEMO}", headers=_as(visitor))
    assert response.status_code == 201, response.text
    assert _stored_visitor(database_url, response.json()["id"]) == visitor


@pytest.mark.req("RS-110", criterion=2)
def test_a_process_started_from_a_template_carries_the_visitor(
    demo_client: TestClient, database_url: str
) -> None:
    template = catalog_files()["any-sector"]["templates"][0]
    steps = [{**step, "minutes_per_execution": "5"} for step in template["steps"]]
    body = {"name": template["name"], "executions_per_month": 10, "steps": steps}
    visitor = uuid4()
    response = demo_client.post("/api/processes", json=body, headers=_as(visitor))
    assert response.status_code == 201, response.text
    assert _stored_visitor(database_url, response.json()["id"]) == visitor


@pytest.mark.req("RS-110", criterion=2)
def test_a_first_request_stores_the_visitor_it_was_given(
    demo_client: TestClient, database_url: str
) -> None:
    response = demo_client.post("/api/processes", json=process_payload())
    header = _set_cookie(response)
    assert header is not None
    issued = UUID(_cookie_attributes(header)[0])
    assert _stored_visitor(database_url, response.json()["id"]) == issued


@pytest.mark.req("RS-110", criterion=3)
def test_each_visitor_lists_only_their_own_processes(demo_client: TestClient) -> None:
    alice, bob = uuid4(), uuid4()
    alices = {_create(demo_client, alice, name="Alice's"), _create(demo_client, alice)}
    bobs = {_create(demo_client, bob, name="Bob's")}
    assert _listed(demo_client, alice) == alices
    assert _listed(demo_client, bob) == bobs


@pytest.mark.req("RS-110", criterion=3)
def test_a_new_visitor_lists_nothing(demo_client: TestClient) -> None:
    _create(demo_client, uuid4())
    assert _listed(demo_client) == set()


@pytest.mark.req("RS-110", criterion=4)
@pytest.mark.parametrize("reader", ["owner", "other", "none"])
def test_a_process_opens_by_id_for_any_visitor(demo_client: TestClient, reader: str) -> None:
    owner = uuid4()
    process_id = _create(demo_client, owner)
    headers = {"owner": _as(owner), "other": _as(uuid4()), "none": {}}[reader]
    response = demo_client.get(f"/api/processes/{process_id}", headers=headers)
    assert response.status_code == 200
    assert response.json()["id"] == process_id


@pytest.mark.req("RS-110", criterion=5)
def test_outside_the_public_demo_no_cookie_is_set(client: TestClient) -> None:
    responses = [
        client.get("/api/processes"),
        client.get("/api/meta"),
        client.post("/api/processes", json=process_payload()),
    ]
    assert [_set_cookie(response) for response in responses] == [None, None, None]


@pytest.mark.req("RS-110", criterion=5)
def test_outside_the_public_demo_every_process_is_listed(
    client: TestClient, database_url: str
) -> None:
    mine, theirs = _create(client, uuid4()), _create(client, uuid4())
    without_cookie = client.post("/api/processes", json=process_payload()).json()["id"]
    assert _listed(client) == {mine, theirs, without_cookie}
    assert _stored_visitor(database_url, without_cookie) is None


@pytest.mark.req("RS-110", criterion=5)
def test_outside_the_public_demo_a_cookie_is_ignored(client: TestClient, database_url: str) -> None:
    assert _stored_visitor(database_url, _create(client, uuid4())) is None


@pytest.mark.req("RS-110", criterion=6)
def test_no_response_body_holds_the_visitor_id(demo_client: TestClient) -> None:
    visitor = uuid4()
    headers = _as(visitor)
    created = demo_client.post("/api/processes", json=process_payload(), headers=headers)
    process_id = created.json()["id"]
    responses = [
        created,
        demo_client.post(f"/api/demo-processes/{DEMO}", headers=headers),
        demo_client.get("/api/processes", headers=headers),
        demo_client.get(f"/api/processes/{process_id}", headers=headers),
        demo_client.patch(f"/api/processes/{process_id}", json={"name": "x"}, headers=headers),
        demo_client.post(f"/api/processes/{process_id}/analyses", json={}, headers=headers),
        demo_client.get("/api/meta", headers=headers),
        demo_client.get("/api/openapi.json", headers=headers),
    ]
    assert [r.status_code for r in responses if r.status_code >= 400] == []
    assert [r.request.url.path for r in responses if str(visitor) in r.text] == []


@pytest.mark.req("RS-110", criterion=6)
def test_a_new_visitor_id_travels_only_in_the_cookie_header(demo_client: TestClient) -> None:
    response = demo_client.post("/api/processes", json=process_payload())
    header = _set_cookie(response)
    assert header is not None
    assert _cookie_attributes(header)[0] not in response.text
