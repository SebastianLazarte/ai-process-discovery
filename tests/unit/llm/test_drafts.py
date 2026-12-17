"""The draft contract at the LLM boundary: schema, prompt and fake provider (RS-98).

A draft carries the qualitative traits of each step and nowhere to put a number, so the
person types every figure as with a template (hard rule 2).
"""

from typing import Any, get_args

import pytest
from pydantic import ValidationError

from app.domain.enums import InputType, IntegrationReadiness, Level
from app.llm.prompts import DRAFT_PROMPT_VERSION, DRAFT_SYSTEM_PROMPT, build_draft_prompt
from app.llm.providers.fake import FakeLLMProvider
from app.llm.schemas import (
    FORBIDDEN_DRAFT_FIELDS,
    LLMDraftOutput,
    LLMDraftRequest,
    LLMDraftStep,
)
from app.models.schemas.process import StepTraits

SPANISH = (
    "Recibimos las facturas de los proveedores por correo. "
    "Las registramos en el ERP. "
    "El responsable de compras las aprueba y tesorería programa el pago."
)


def _property_names(schema: Any) -> set[str]:
    names: set[str] = set()
    if isinstance(schema, dict):
        for key, value in schema.items():
            if key == "properties" and isinstance(value, dict):
                names.update(value)
            names |= _property_names(value)
    elif isinstance(schema, list):
        for item in schema:
            names |= _property_names(item)
    return names


def _types(schema: Any) -> set[str]:
    found: set[str] = set()
    if isinstance(schema, dict):
        if isinstance(schema.get("type"), str):
            found.add(schema["type"])
        for value in schema.values():
            found |= _types(value)
    elif isinstance(schema, list):
        for item in schema:
            found |= _types(item)
    return found


@pytest.mark.req("RS-98", criterion=2)
def test_draft_output_schema_has_no_field_for_a_figure() -> None:
    names = _property_names(LLMDraftOutput.model_json_schema())
    assert names & FORBIDDEN_DRAFT_FIELDS == set()
    assert {"steps", "repetitiveness", "criticality"} <= names


@pytest.mark.req("RS-98", criterion=2)
def test_draft_output_schema_has_no_numeric_type_at_all() -> None:
    assert _types(LLMDraftOutput.model_json_schema()) & {"number", "integer"} == set()


@pytest.mark.req("RS-98", criterion=2)
def test_forbidden_draft_fields_name_minutes_rates_executions_and_money() -> None:
    expected = {"minutes_per_execution", "occurrence_rate", "exception_rate"}
    expected |= {"executions_per_month", "hourly_cost", "score", "savings", "payback", "roi"}
    assert expected <= FORBIDDEN_DRAFT_FIELDS


@pytest.mark.req("RS-98", criterion=2)
def test_draft_output_rejects_a_figure_sent_as_an_extra_field() -> None:
    step = FakeLLMProvider().draft_process(LLMDraftRequest(description="Approve.")).steps[0]
    with pytest.raises(ValidationError):
        LLMDraftStep.model_validate({**step.model_dump(), "minutes_per_execution": 4})


@pytest.mark.req("RS-98", criterion=1)
def test_a_drafted_step_has_the_same_traits_as_a_template_step() -> None:
    traits_without_numbers = set(StepTraits.model_fields)
    assert set(LLMDraftStep.model_fields) == traits_without_numbers


@pytest.mark.req("RS-98", criterion=3)
def test_fake_provider_drafts_the_same_answer_every_time() -> None:
    provider = FakeLLMProvider()
    request = LLMDraftRequest(description=SPANISH)
    assert provider.draft_process(request) == provider.draft_process(request)


@pytest.mark.req("RS-98", criterion=3)
def test_fake_provider_drafts_one_step_per_sentence() -> None:
    draft = FakeLLMProvider().draft_process(LLMDraftRequest(description=SPANISH))
    assert [step.name for step in draft.steps] == [
        "Recibimos las facturas de los proveedores por correo",
        "Las registramos en el ERP",
        "El responsable de compras las aprueba y tesorería programa el pago",
    ]


@pytest.mark.req("RS-98", criterion=3)
def test_fake_provider_records_each_draft_request() -> None:
    provider = FakeLLMProvider()
    request = LLMDraftRequest(description="Approve the invoice.")
    provider.draft_process(request)
    assert provider.draft_calls == [request]


@pytest.mark.req("RS-98", criterion=6)
def test_fake_draft_keeps_the_language_of_the_description() -> None:
    draft = FakeLLMProvider().draft_process(LLMDraftRequest(description=SPANISH))
    assert draft.process_name.startswith("Recibimos las facturas")
    assert draft.process_description == SPANISH


@pytest.mark.req("RS-98", criterion=6)
def test_draft_enums_stay_the_application_values_whatever_the_language() -> None:
    allowed = {
        "repetitiveness": set(Level),
        "rule_clarity": set(Level),
        "criticality": set(Level),
        "input_type": set(InputType),
        "integration_readiness": set(IntegrationReadiness),
    }
    for field, values in allowed.items():
        literal = LLMDraftStep.model_fields[field].annotation
        assert set(get_args(literal)) == {value.value for value in values}, field


@pytest.mark.req("RS-98", criterion=6)
def test_draft_prompt_asks_for_the_language_of_the_description_and_fixed_enums() -> None:
    assert "same language as the description" in DRAFT_SYSTEM_PROMPT
    assert "enum values exactly as given" in DRAFT_SYSTEM_PROMPT


@pytest.mark.req("RS-98", criterion=2)
def test_draft_prompt_is_versioned_and_asks_for_no_figure() -> None:
    assert DRAFT_PROMPT_VERSION.startswith("process-draft-")
    assert "never estimate minutes" in DRAFT_SYSTEM_PROMPT
    assert "Approve the invoice." in build_draft_prompt(
        LLMDraftRequest(description="Approve the invoice.")
    )
