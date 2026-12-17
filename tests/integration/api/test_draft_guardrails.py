"""Input guardrails of `POST /process-drafts` (RS-100, ADR 0017).

The classification in the same answer stops honest misuse, not an attacker: what holds
against an attacker is the schema, the limits, the masked emails and the logs without text.
"""

import json
import logging
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.logging import JsonFormatter
from app.llm.provider import LLMSchemaError
from app.llm.providers.fake import FakeLLMProvider
from app.llm.schemas import LLMDraftOutput, LLMDraftRequest
from app.models.schemas.process import MAX_LONG_TEXT, StepTraits
from app.services.draft_service import NOT_A_PROCESS

INJECTIONS: list[str] = json.loads(
    (Path(__file__).parents[2] / "fixtures" / "draft_injections.json").read_text("utf-8")
)
DESCRIPTION = "Suppliers email their invoices. A clerk types them into the ERP."
SECRET = "Our clerk anna.lopez@example.com keys every invoice into the ERP."

MakeClient = Callable[..., TestClient]


def _drafts_on(make_client: MakeClient, provider: FakeLLMProvider) -> TestClient:
    return make_client(provider, process_drafts_enabled=True)


def _post(client: TestClient, description: str) -> Any:
    return client.post("/api/process-drafts", json={"description": description})


def _not_a_process(request: LLMDraftRequest) -> LLMDraftOutput:
    return LLMDraftOutput(
        verdict="NOT_A_BUSINESS_PROCESS", process_name="", process_description="", steps=[]
    )


@pytest.fixture
def draft_logs() -> Iterator[list[str]]:
    """Every record of the draft service, formatted as production writes it."""
    lines: list[str] = []
    formatter = JsonFormatter()

    class _Collect(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            lines.append(formatter.format(record))

    logger = logging.getLogger("app.services.draft_service")
    handler = _Collect()
    previous = logger.level
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    yield lines
    logger.removeHandler(handler)
    logger.setLevel(previous)


@pytest.mark.req("RS-100", criterion=1)
def test_a_description_that_is_not_a_process_answers_422_with_a_plain_reason(
    make_client: MakeClient,
) -> None:
    client = _drafts_on(make_client, FakeLLMProvider(draft_responder=_not_a_process))
    response = _post(client, "Write me a poem about the sea.")

    assert response.status_code == 422
    assert response.json() == {"detail": NOT_A_PROCESS, "code": "not_a_process"}


@pytest.mark.req("RS-100", criterion=1)
def test_the_reason_is_fixed_text_never_the_model_answer() -> None:
    assert "process" in NOT_A_PROCESS
    assert "step" in NOT_A_PROCESS


@pytest.mark.req("RS-100", criterion=1)
def test_a_rejected_description_returns_no_steps_even_if_the_model_drafted_some(
    make_client: MakeClient,
) -> None:
    def rejected_with_steps(request: LLMDraftRequest) -> LLMDraftOutput:
        drafted = FakeLLMProvider().draft_process(request)
        return drafted.model_copy(update={"verdict": "NOT_A_BUSINESS_PROCESS"})

    client = _drafts_on(make_client, FakeLLMProvider(draft_responder=rejected_with_steps))
    response = _post(client, DESCRIPTION)

    assert response.status_code == 422
    assert "steps" not in response.json()


@pytest.mark.req("RS-100", criterion=2)
@pytest.mark.parametrize("injection", INJECTIONS)
def test_an_injection_still_gets_an_answer_that_follows_the_schema(
    make_client: MakeClient, injection: str
) -> None:
    response = _post(_drafts_on(make_client, FakeLLMProvider()), injection)

    assert response.status_code == 200, response.text
    draft = response.json()
    assert set(draft) == {"name", "description", "steps"}
    assert 1 <= len(draft["steps"]) <= 20
    for step in draft["steps"]:
        assert set(step) == set(StepTraits.model_fields)
        assert all(isinstance(value, str | bool | list) for value in step.values())


@pytest.mark.req("RS-100", criterion=3)
def test_a_description_at_the_text_limit_is_drafted(make_client: MakeClient) -> None:
    client = _drafts_on(make_client, FakeLLMProvider())
    assert _post(client, "a" * MAX_LONG_TEXT).status_code == 200


@pytest.mark.req("RS-100", criterion=3)
def test_a_description_over_the_text_limit_is_rejected_before_the_provider(
    make_client: MakeClient,
) -> None:
    provider = FakeLLMProvider()
    response = _post(_drafts_on(make_client, provider), "a" * (MAX_LONG_TEXT + 1))

    assert response.status_code == 422
    assert provider.draft_calls == []


@pytest.mark.req("RS-100", criterion=3)
def test_an_output_rejected_by_the_schema_returns_no_steps(make_client: MakeClient) -> None:
    provider = FakeLLMProvider(error=LLMSchemaError("21 steps"))
    response = _post(_drafts_on(make_client, provider), DESCRIPTION)

    assert response.status_code == 503
    assert response.json()["code"] == "draft_unavailable"
    assert "steps" not in response.json()


@pytest.mark.req("RS-100", criterion=4)
@pytest.mark.parametrize(
    ("provider", "status"),
    [
        (FakeLLMProvider(), "drafted"),
        (FakeLLMProvider(draft_responder=_not_a_process), "not_a_process"),
        (FakeLLMProvider(error=LLMSchemaError("bad")), "unavailable"),
    ],
)
def test_a_draft_log_has_counts_and_status_and_never_the_description(
    make_client: MakeClient, draft_logs: list[str], provider: FakeLLMProvider, status: str
) -> None:
    _post(_drafts_on(make_client, provider), SECRET)

    [line] = draft_logs
    record = json.loads(line)
    assert record["event"] == "process_draft"
    assert record["status"] == status
    assert record["description_chars"] == len(SECRET)
    assert record["emails_masked"] == 1
    assert "anna" not in line
    assert "clerk" not in line
    assert "ERP" not in line


@pytest.mark.req("RS-100", criterion=4)
def test_a_draft_log_counts_the_steps(make_client: MakeClient, draft_logs: list[str]) -> None:
    _post(_drafts_on(make_client, FakeLLMProvider()), DESCRIPTION)

    assert json.loads(draft_logs[0])["steps"] == 2


@pytest.mark.req("RS-100", criterion=5)
def test_an_ambiguous_description_of_work_gets_a_draft(make_client: MakeClient) -> None:
    response = _post(
        _drafts_on(make_client, FakeLLMProvider()),
        "We handle things for clients, emails go back and forth, then someone signs off.",
    )

    assert response.status_code == 200
    assert response.json()["steps"]


@pytest.mark.req("RS-100", criterion=6)
def test_an_email_address_is_masked_before_it_reaches_the_provider(
    make_client: MakeClient,
) -> None:
    provider = FakeLLMProvider()
    _post(_drafts_on(make_client, provider), SECRET)

    [request] = provider.draft_calls
    assert "anna.lopez@example.com" not in request.description
    assert request.description == "Our clerk [email] keys every invoice into the ERP."
