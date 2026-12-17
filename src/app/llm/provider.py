from typing import Protocol

from app.llm.schemas import LLMAnalysisOutput, LLMAnalysisRequest, LLMDraftOutput, LLMDraftRequest


class LLMProviderError(Exception):
    """Base for every provider failure. Services only ever catch this family."""

    kind = "provider_error"


class LLMTimeoutError(LLMProviderError):
    kind = "timeout"


class LLMSchemaError(LLMProviderError):
    """The model answered, but not with data matching ``LLMAnalysisOutput``."""

    kind = "invalid_output"


class LLMRefusalError(LLMProviderError):
    kind = "refusal"


class LLMConfigurationError(LLMProviderError):
    kind = "configuration"


class LLMProvider(Protocol):
    """What the analysis and draft services need from any model provider."""

    # Docstrings as bodies: CodeQL reads a bare `...` as a statement with no effect.

    @property
    def name(self) -> str:
        """Short provider id, logged with each call."""

    @property
    def model(self) -> str:
        """Model of the analysis, stored with each analysis."""

    def analyze_process(self, request: LLMAnalysisRequest) -> LLMAnalysisOutput:
        """Interpret the steps of an analysed process, never producing a number."""

    def draft_process(self, request: LLMDraftRequest) -> LLMDraftOutput:
        """Draft the steps of a described process with qualitative traits only (RS-98)."""
