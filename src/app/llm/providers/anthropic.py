"""Anthropic adapter: structured output validated against the LLM contracts.

Everything provider-specific stays in this module: SDK client, model, timeouts,
retries, refusal fallbacks and error mapping. Callers only see ``LLMProviderError``.
"""

import logging
from typing import Any

import anthropic
from pydantic import BaseModel, ValidationError

from app.core.config import Settings
from app.llm.prompts import (
    DRAFT_SYSTEM_PROMPT,
    SYSTEM_PROMPT,
    build_draft_prompt,
    build_user_prompt,
)
from app.llm.provider import (
    LLMConfigurationError,
    LLMProviderError,
    LLMRefusalError,
    LLMSchemaError,
    LLMTimeoutError,
)
from app.llm.schemas import LLMAnalysisOutput, LLMAnalysisRequest, LLMDraftOutput, LLMDraftRequest

logger = logging.getLogger(__name__)

# Server-side refusal fallback: if a safety classifier declines, the API re-runs the
# request on Anthropic's recommended fallback model inside the same call.
FALLBACK_BETA = "server-side-fallback-2026-07-01"
MAX_OUTPUT_TOKENS = 16000


class AnthropicProvider:
    def __init__(
        self, client: anthropic.Anthropic, model: str, draft_model: str | None = None
    ) -> None:
        self._client = client
        self._model = model
        # Drafts use the analysis model unless they have their own (RS-98, PR #199).
        self._draft_model = draft_model or model

    @classmethod
    def from_settings(cls, settings: Settings) -> "AnthropicProvider":
        api_key = (
            settings.anthropic_api_key.get_secret_value() if settings.anthropic_api_key else None
        )
        try:
            client = anthropic.Anthropic(
                # None lets the SDK resolve credentials itself (env var or CLI profile).
                api_key=api_key,
                timeout=settings.llm_timeout_seconds,
                max_retries=settings.llm_max_retries,
            )
        except anthropic.AnthropicError as exc:
            raise LLMConfigurationError(f"cannot create Anthropic client: {exc}") from exc
        return cls(client, settings.anthropic_model, settings.draft_model)

    @property
    def name(self) -> str:
        return "anthropic"

    @property
    def model(self) -> str:
        return self._model

    @property
    def draft_model(self) -> str:
        return self._draft_model

    def analyze_process(self, request: LLMAnalysisRequest) -> LLMAnalysisOutput:
        return self._parse(
            model=self._model,
            system=SYSTEM_PROMPT,
            user=build_user_prompt(request),
            output_format=LLMAnalysisOutput,
        )

    def draft_process(self, request: LLMDraftRequest) -> LLMDraftOutput:
        return self._parse(
            model=self._draft_model,
            system=DRAFT_SYSTEM_PROMPT,
            user=build_draft_prompt(request),
            output_format=LLMDraftOutput,
        )

    def _parse[Output: BaseModel](
        self, *, model: str, system: str, user: str, output_format: type[Output]
    ) -> Output:
        response = self._call(
            model=model,
            max_tokens=MAX_OUTPUT_TOKENS,
            system=system,
            messages=[{"role": "user", "content": user}],
            output_format=output_format,
            output_config={"effort": "medium"},
            betas=[FALLBACK_BETA],
            fallbacks="default",
        )

        logger.info(
            "llm_call_completed",
            extra={
                "provider": self.name,
                "model": response.model,
                "stop_reason": response.stop_reason,
                "input_tokens": response.usage.input_tokens,
                "output_tokens": response.usage.output_tokens,
            },
        )

        if response.stop_reason == "refusal":
            raise LLMRefusalError("the model declined the request")
        if response.stop_reason == "max_tokens":
            raise LLMSchemaError("model output was truncated")
        parsed = response.parsed_output
        if not isinstance(parsed, output_format):
            raise LLMSchemaError("model returned no structured output")
        return parsed

    def _call(self, **kwargs: Any) -> Any:
        try:
            return self._client.beta.messages.parse(**kwargs)
        except ValidationError as exc:
            raise LLMSchemaError(
                f"model output does not match the schema ({exc.error_count()} errors)"
            ) from exc
        except anthropic.APITimeoutError as exc:
            raise LLMTimeoutError("provider timed out") from exc
        except (
            anthropic.AuthenticationError,
            anthropic.PermissionDeniedError,
            anthropic.NotFoundError,
        ) as exc:
            raise LLMConfigurationError(
                f"provider rejected the configuration: {exc.status_code}"
            ) from exc
        except anthropic.RateLimitError as exc:
            raise LLMProviderError("provider rate limit reached") from exc
        except anthropic.APIStatusError as exc:
            raise LLMProviderError(f"provider returned HTTP {exc.status_code}") from exc
        except anthropic.APIConnectionError as exc:
            raise LLMProviderError("cannot reach the provider") from exc
