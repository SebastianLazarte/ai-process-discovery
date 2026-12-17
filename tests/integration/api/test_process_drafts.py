"""`POST /process-drafts` drafts the steps of a described process with the LLM (RS-98).

The draft is returned and never stored: the person reviews it and creates the process,
typing every number as with a template.
"""

from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.llm.provider import LLMProvider, LLMTimeoutError
from app.llm.providers.fake import FakeLLMProvider
from app.llm.schemas import LLMDraftOutput
from app.models.schemas.process import StepTraits

DESCRIPTION = (
    "Suppliers email their invoices to accounts payable. "
    "A clerk types each invoice into the ERP. "
    "The buyer approves it and treasury schedules the payment."
)
NUMBERS = {"minutes_per_execution", "occurrence_rate", "exception_rate", "frequency"}

MakeClient = Callable[..., TestClient]


def _drafts_on(make_client: MakeClient, provider: LLMProvider | None = None) -> TestClient:
    return make_client(provider or FakeLLMProvider(), process_drafts_enabled=True)


def _draft(client: TestClient, description: str = DESCRIPTION) -> dict[str, Any]:
    response = client.post("/api/process-drafts", json={"description": description})
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


@pytest.mark.req("RS-98", criterion=1)
def test_a_draft_returns_one_step_per_sentence_with_template_traits(
    make_client: MakeClient,
) -> None:
    draft = _draft(_drafts_on(make_client))

    assert len(draft["steps"]) == 3
    for step in draft["steps"]:
        assert set(step) == set(StepTraits.model_fields)


@pytest.mark.req("RS-98", criterion=1)
def test_a_draft_names_the_process_and_keeps_its_description(make_client: MakeClient) -> None:
    draft = _draft(_drafts_on(make_client))

    assert draft["name"] == "Suppliers email their invoices to accounts payable"
    assert draft["description"] == DESCRIPTION


@pytest.mark.req("RS-98", criterion=1)
def test_a_draft_stores_nothing(make_client: MakeClient) -> None:
    client = _drafts_on(make_client)
    _draft(client)

    assert client.get("/api/processes").json() == []


@pytest.mark.req("RS-98", criterion=2)
def test_a_draft_carries_no_number(make_client: MakeClient) -> None:
    draft = _draft(_drafts_on(make_client))

    assert not {"executions_per_month", "hourly_cost"} & set(draft)
    for step in draft["steps"]:
        assert not NUMBERS & set(step)


@pytest.mark.req("RS-98", criterion=3)
def test_the_fake_provider_drafts_the_same_answer_twice(make_client: MakeClient) -> None:
    client = _drafts_on(make_client)
    assert _draft(client) == _draft(client)


@pytest.mark.req("RS-98", criterion=4)
def test_drafts_answer_404_while_they_are_off_by_default(
    make_client: MakeClient, fake_provider: FakeLLMProvider
) -> None:
    client = make_client(fake_provider)
    response = client.post("/api/process-drafts", json={"description": DESCRIPTION})

    assert response.status_code == 404
    assert response.json()["code"] == "not_found"
    assert fake_provider.draft_calls == []


@pytest.mark.req("RS-98", criterion=4)
def test_drafts_answer_404_while_off_even_for_an_invalid_body(make_client: MakeClient) -> None:
    client = make_client(FakeLLMProvider())
    assert client.post("/api/process-drafts", json={}).status_code == 404


@pytest.mark.req("RS-98", criterion=6)
def test_a_spanish_description_gets_a_spanish_draft_with_the_same_enums(
    make_client: MakeClient,
) -> None:
    draft = _draft(
        _drafts_on(make_client),
        "Recibimos las facturas por correo. Las registramos en el ERP.",
    )

    assert [step["name"] for step in draft["steps"]] == [
        "Recibimos las facturas por correo",
        "Las registramos en el ERP",
    ]
    assert {step["repetitiveness"] for step in draft["steps"]} <= {
        "LOW",
        "MEDIUM",
        "HIGH",
        "UNKNOWN",
    }


def test_an_unavailable_provider_answers_503_so_the_client_can_fall_back(
    make_client: MakeClient,
) -> None:
    client = _drafts_on(make_client, FakeLLMProvider(error=LLMTimeoutError("slow")))
    response = client.post("/api/process-drafts", json={"description": DESCRIPTION})

    assert response.status_code == 503
    assert response.json()["code"] == "draft_unavailable"
    assert "steps" not in response.json()


def test_an_empty_description_is_rejected(make_client: MakeClient) -> None:
    client = _drafts_on(make_client)
    assert client.post("/api/process-drafts", json={"description": ""}).status_code == 422


def test_an_answer_that_breaks_the_contract_answers_503(make_client: MakeClient) -> None:
    empty = LLMDraftOutput(
        verdict="BUSINESS_PROCESS", process_name="Invoices", process_description="", steps=[]
    )
    client = _drafts_on(make_client, FakeLLMProvider(draft_responder=lambda _: empty))
    response = client.post("/api/process-drafts", json={"description": DESCRIPTION})

    assert response.status_code == 503
    assert response.json()["code"] == "draft_unavailable"
