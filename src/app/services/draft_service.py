"""AI draft of a process from a description (RS-98) behind input guardrails (RS-100).

The LLM interprets the description and proposes steps with qualitative traits. Nothing is
stored and no number is proposed: the person reviews the draft and types every figure, as
with a catalog template (hard rule 2, ADR 0001).

Guardrails (ADR 0017): email addresses are masked before the provider sees the text, the
answer is bound to a schema of at most 20 steps with known enum values, a description the
model calls not a business process gets a fixed reason and no steps, and the log holds
counts and a status, never the description.
"""

import logging
from typing import Literal

from pydantic import ValidationError

from app.core.errors import DraftUnavailableError, NotABusinessProcessError
from app.llm.prompts import DRAFT_PROMPT_VERSION
from app.llm.provider import LLMProvider, LLMProviderError
from app.llm.redaction import mask_emails
from app.llm.schemas import LLMDraftOutput, LLMDraftRequest
from app.models.schemas.draft import ProcessDraft, ProcessDraftCreate
from app.models.schemas.process import StepTraits

logger = logging.getLogger(__name__)

UNAVAILABLE = "The AI draft is not available right now. Describe the process step by step."
# Fixed text: the model's own words never reach the person when a description is refused.
NOT_A_PROCESS = (
    "This does not read as a business process. Describe the work a team does, "
    "step by step, from what starts it to what it produces."
)

DraftStatus = Literal["drafted", "not_a_process", "unavailable"]


class DraftService:
    def __init__(self, provider: LLMProvider) -> None:
        self._provider = provider

    def draft(self, data: ProcessDraftCreate) -> ProcessDraft:
        description, emails_masked = mask_emails(data.description)
        log = _DraftLog(len(data.description), emails_masked)
        try:
            output = self._provider.draft_process(LLMDraftRequest(description=description))
            if output.verdict == "NOT_A_BUSINESS_PROCESS":
                log.write("not_a_process")
                raise NotABusinessProcessError(NOT_A_PROCESS)
            draft = _to_draft(output)
        except (LLMProviderError, ValidationError) as exc:
            log.write("unavailable", error=getattr(exc, "kind", "invalid_output"))
            raise DraftUnavailableError(UNAVAILABLE) from exc
        log.write("drafted", steps=len(draft.steps))
        return draft


class _DraftLog:
    """One record per request: sizes, counts and the outcome, never the text."""

    def __init__(self, description_chars: int, emails_masked: int) -> None:
        self._fields = {
            "description_chars": description_chars,
            "emails_masked": emails_masked,
            "prompt_version": DRAFT_PROMPT_VERSION,
        }

    def write(self, status: DraftStatus, steps: int = 0, error: str | None = None) -> None:
        extra = {**self._fields, "status": status, "steps": steps}
        if error is not None:
            extra["error"] = error
        logger.info("process_draft", extra=extra)


def _to_draft(output: LLMDraftOutput) -> ProcessDraft:
    """The answer becomes the HTTP contract, whose limits validate it once more."""
    return ProcessDraft(
        name=output.process_name,
        description=output.process_description,
        steps=[StepTraits.model_validate(step.model_dump()) for step in output.steps],
    )
