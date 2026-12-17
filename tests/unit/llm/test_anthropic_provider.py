"""AnthropicProvider with a stubbed SDK client: no network, no key (RS-29)."""

from types import SimpleNamespace
from typing import Any

import anthropic
import httpx2
import pytest
from pydantic import BaseModel, ValidationError

from app.core.config import Settings
from app.llm.prompts import DRAFT_SYSTEM_PROMPT
from app.llm.provider import (
    LLMConfigurationError,
    LLMProviderError,
    LLMRefusalError,
    LLMSchemaError,
    LLMTimeoutError,
)
from app.llm.providers import build_provider
from app.llm.providers.anthropic import AnthropicProvider
from app.llm.providers.fake import FakeLLMProvider
from app.llm.schemas import LLMAnalysisOutput, LLMAnalysisRequest, LLMDraftOutput, LLMDraftRequest

REQUEST = LLMAnalysisRequest(process_name="P", process_description="D", steps=[])
VALID = LLMAnalysisOutput(
    step_assessments=[], architecture_recommendations=[], process_risks=[], unknowns=[]
)


class _Messages:
    def __init__(self, outcome: Any) -> None:
        self.outcome = outcome
        self.kwargs: dict[str, Any] = {}

    def parse(self, **kwargs: Any) -> Any:
        self.kwargs = kwargs
        if isinstance(self.outcome, BaseException):
            raise self.outcome
        return self.outcome


def _provider(outcome: Any) -> tuple[AnthropicProvider, _Messages]:
    messages = _Messages(outcome)
    client = SimpleNamespace(beta=SimpleNamespace(messages=messages))
    return AnthropicProvider(client, "claude-opus-5"), messages  # type: ignore[arg-type]


def _response(stop_reason: str = "end_turn", parsed: BaseModel | None = VALID) -> Any:
    return SimpleNamespace(
        model="claude-opus-5",
        stop_reason=stop_reason,
        usage=SimpleNamespace(input_tokens=10, output_tokens=20),
        parsed_output=parsed,
    )


def _http_response(status: int) -> httpx2.Response:
    return httpx2.Response(status, request=httpx2.Request("POST", "https://api.anthropic.com"))


def _validation_error() -> ValidationError:
    class Model(BaseModel):
        x: int

    try:
        Model.model_validate({"x": "not a number"})
    except ValidationError as exc:
        return exc
    raise AssertionError


def test_valid_output_is_accepted_and_request_is_structured() -> None:
    provider, messages = _provider(_response())
    assert provider.analyze_process(REQUEST) == VALID
    assert messages.kwargs["output_format"] is LLMAnalysisOutput
    assert messages.kwargs["model"] == "claude-opus-5"
    assert messages.kwargs["fallbacks"] == "default"
    assert provider.name == "anthropic"
    assert provider.model == "claude-opus-5"


@pytest.mark.parametrize(
    ("outcome", "error"),
    [
        (_validation_error(), LLMSchemaError),
        (_response(stop_reason="refusal"), LLMRefusalError),
        (_response(stop_reason="max_tokens"), LLMSchemaError),
        (_response(parsed=None), LLMSchemaError),
        (anthropic.APITimeoutError(httpx2.Request("POST", "https://x")), LLMTimeoutError),
        (
            anthropic.AuthenticationError("bad key", response=_http_response(401), body=None),
            LLMConfigurationError,
        ),
        (
            anthropic.RateLimitError("slow down", response=_http_response(429), body=None),
            LLMProviderError,
        ),
        (
            anthropic.InternalServerError("boom", response=_http_response(500), body=None),
            LLMProviderError,
        ),
        (
            anthropic.APIConnectionError(request=httpx2.Request("POST", "https://x")),
            LLMProviderError,
        ),
    ],
)
def test_failures_are_normalised(outcome: Any, error: type[LLMProviderError]) -> None:
    provider, _ = _provider(outcome)
    with pytest.raises(error):
        provider.analyze_process(REQUEST)


def test_build_provider_picks_the_configured_adapter() -> None:
    assert isinstance(build_provider(Settings(llm_provider="fake")), FakeLLMProvider)
    provider = build_provider(Settings(llm_provider="anthropic", anthropic_api_key="test-key"))  # type: ignore[arg-type]
    assert isinstance(provider, AnthropicProvider)


# Drafts of a process from a description (RS-98)

DRAFT_REQUEST = LLMDraftRequest(description="Approve the supplier invoice.")
DRAFT = LLMDraftOutput(
    verdict="BUSINESS_PROCESS", process_name="Invoices", process_description="", steps=[]
)


def _draft_provider(draft_model: str | None) -> tuple[AnthropicProvider, _Messages]:
    messages = _Messages(_response(parsed=DRAFT))
    client = SimpleNamespace(beta=SimpleNamespace(messages=messages))
    provider = AnthropicProvider(client, "claude-opus-5", draft_model)  # type: ignore[arg-type]
    return provider, messages


@pytest.mark.req("RS-98", criterion=5)
def test_drafts_use_the_analysis_model_when_no_draft_model_is_set() -> None:
    provider, messages = _draft_provider(None)
    provider.draft_process(DRAFT_REQUEST)
    assert messages.kwargs["model"] == "claude-opus-5"


@pytest.mark.req("RS-98", criterion=5)
def test_an_empty_draft_model_falls_back_to_the_analysis_model() -> None:
    provider, messages = _draft_provider("")
    provider.draft_process(DRAFT_REQUEST)
    assert messages.kwargs["model"] == "claude-opus-5"


@pytest.mark.req("RS-98", criterion=5)
def test_drafts_use_their_own_model_when_one_is_set() -> None:
    provider, messages = _draft_provider("claude-sonnet-5")
    provider.draft_process(DRAFT_REQUEST)
    assert messages.kwargs["model"] == "claude-sonnet-5"
    assert provider.model == "claude-opus-5"


@pytest.mark.req("RS-98", criterion=5)
def test_the_draft_model_setting_is_unset_by_default() -> None:
    assert Settings().draft_model is None


@pytest.mark.req("RS-98", criterion=5)
def test_the_factory_passes_the_draft_model_setting_to_the_adapter() -> None:
    settings = Settings(
        llm_provider="anthropic",
        anthropic_api_key="test-key",  # type: ignore[arg-type]
        anthropic_model="claude-opus-5",
        draft_model="claude-sonnet-5",
    )
    provider = build_provider(settings)
    assert isinstance(provider, AnthropicProvider)
    assert provider.draft_model == "claude-sonnet-5"


@pytest.mark.req("RS-98", criterion=1)
def test_a_valid_draft_is_returned_as_structured_output() -> None:
    provider, messages = _provider(_response(parsed=DRAFT))
    assert provider.draft_process(DRAFT_REQUEST) == DRAFT
    assert messages.kwargs["output_format"] is LLMDraftOutput
    assert messages.kwargs["system"] == DRAFT_SYSTEM_PROMPT
    assert "Approve the supplier invoice." in messages.kwargs["messages"][0]["content"]


@pytest.mark.req("RS-98", criterion=1)
@pytest.mark.parametrize(
    ("outcome", "error"),
    [
        (_validation_error(), LLMSchemaError),
        (_response(stop_reason="refusal"), LLMRefusalError),
        (_response(stop_reason="max_tokens"), LLMSchemaError),
        (_response(parsed=None), LLMSchemaError),
        (anthropic.APITimeoutError(httpx2.Request("POST", "https://x")), LLMTimeoutError),
        (
            anthropic.APIConnectionError(request=httpx2.Request("POST", "https://x")),
            LLMProviderError,
        ),
    ],
)
def test_draft_failures_are_normalised(outcome: Any, error: type[LLMProviderError]) -> None:
    provider, _ = _provider(outcome)
    with pytest.raises(error):
        provider.draft_process(DRAFT_REQUEST)
