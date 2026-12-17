"""HTTP contracts for an AI draft of a process from a description (RS-98).

A draft holds the same qualitative step traits as a catalog template and never a minute, a
rate, an execution count or an hourly cost: the person types every number. It is returned
for review and never stored.
"""

from pydantic import BaseModel, ConfigDict, Field

from app.models.schemas.process import MAX_LONG_TEXT, LongText, StepTraits

# A drafted process has at most this many steps. Larger answers are rejected (RS-100).
MAX_DRAFT_STEPS = 20


class _Schema(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ProcessDraftCreate(_Schema):
    description: str = Field(
        min_length=1,
        max_length=MAX_LONG_TEXT,
        description="The process in the person's own words, in any language.",
    )


class ProcessDraft(_Schema):
    name: str = Field(min_length=1, max_length=200)
    description: LongText = ""
    steps: list[StepTraits] = Field(min_length=1, max_length=MAX_DRAFT_STEPS)
