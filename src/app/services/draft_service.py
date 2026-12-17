"""AI draft of a process from a description (RS-98).

The LLM interprets the description and proposes steps with qualitative traits. Nothing is
stored and no number is proposed: the person reviews the draft and types every figure, as
with a catalog template (hard rule 2, ADR 0001).
"""

from pydantic import ValidationError

from app.core.errors import DraftUnavailableError
from app.llm.provider import LLMProvider, LLMProviderError
from app.llm.schemas import LLMDraftOutput, LLMDraftRequest
from app.models.schemas.draft import ProcessDraft, ProcessDraftCreate
from app.models.schemas.process import StepTraits

UNAVAILABLE = "The AI draft is not available right now. Describe the process step by step."


class DraftService:
    def __init__(self, provider: LLMProvider) -> None:
        self._provider = provider

    def draft(self, data: ProcessDraftCreate) -> ProcessDraft:
        try:
            output = self._provider.draft_process(LLMDraftRequest(description=data.description))
            return _to_draft(output)
        except (LLMProviderError, ValidationError) as exc:
            raise DraftUnavailableError(UNAVAILABLE) from exc


def _to_draft(output: LLMDraftOutput) -> ProcessDraft:
    """The answer becomes the HTTP contract, whose limits validate it once more."""
    return ProcessDraft(
        name=output.process_name,
        description=output.process_description,
        steps=[StepTraits.model_validate(step.model_dump()) for step in output.steps],
    )
