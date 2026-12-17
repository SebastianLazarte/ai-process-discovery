"""Deterministic provider for demos, CI and tests. No network, no key."""

import re
from collections.abc import Callable

from app.llm.provider import LLMProviderError
from app.llm.schemas import (
    LLMAnalysisOutput,
    LLMAnalysisRequest,
    LLMDraftOutput,
    LLMDraftRequest,
    LLMDraftStep,
    LLMProcessRisk,
    LLMStepAssessment,
    SuggestedMethod,
)

_METHOD_BY_RULE: dict[str, SuggestedMethod] = {
    "RULE_BASED": "RULE_BASED",
    "API_INTEGRATION": "API_INTEGRATION",
    "AI_CANDIDATE": "AI_CANDIDATE",
    "MANUAL": "MANUAL",
    "NEEDS_REVIEW": "HYBRID",
}


class FakeLLMProvider:
    """Answers from the rules context with fixed wording.

    Tests can inject a ``responder`` or a ``draft_responder`` to return a specific output, or
    an ``error`` that both analyses and drafts raise.
    """

    def __init__(
        self,
        responder: Callable[[LLMAnalysisRequest], LLMAnalysisOutput] | None = None,
        error: LLMProviderError | None = None,
        draft_responder: Callable[[LLMDraftRequest], LLMDraftOutput] | None = None,
    ) -> None:
        self._responder = responder
        self._error = error
        self._draft_responder = draft_responder
        self.calls: list[LLMAnalysisRequest] = []
        self.draft_calls: list[LLMDraftRequest] = []

    @property
    def name(self) -> str:
        return "fake"

    @property
    def model(self) -> str:
        return "fake-deterministic-v1"

    def analyze_process(self, request: LLMAnalysisRequest) -> LLMAnalysisOutput:
        self.calls.append(request)
        if self._error is not None:
            raise self._error
        if self._responder is not None:
            return self._responder(request)
        return _default_answer(request)

    def draft_process(self, request: LLMDraftRequest) -> LLMDraftOutput:
        self.draft_calls.append(request)
        if self._error is not None:
            raise self._error
        if self._draft_responder is not None:
            return self._draft_responder(request)
        return _default_draft(request)


def _default_answer(request: LLMAnalysisRequest) -> LLMAnalysisOutput:
    steps = []
    for step in request.steps:
        method = _METHOD_BY_RULE.get(step.rules_method, "HYBRID")
        risks = (
            ["Data protection: restrict access and log processing"]
            if (step.handles_sensitive_data)
            else []
        )
        dependencies = [f"Access to {tool}" for tool in step.tools]
        steps.append(
            LLMStepAssessment(
                step_id=step.step_id,
                interpretation=f"{step.name}: {step.description or 'no description given'}",
                suggested_method=method,
                confidence=0.6,
                rationale=(
                    f"Input is {step.input_type.lower().replace('_', ' ')} and integration "
                    f"readiness is {step.integration_readiness.lower()}."
                ),
                dependencies=dependencies,
                risks=risks,
                human_control_recommended=step.handles_sensitive_data
                or step.rules_human_control != "NONE",
                uncertainties=(
                    ["Exception handling is not described"]
                    if step.rules_method == "NEEDS_REVIEW"
                    else []
                ),
            )
        )
    return LLMAnalysisOutput(
        step_assessments=steps,
        architecture_recommendations=[
            "Orchestrate the automated steps from a single workflow engine with retries",
            "Route low-confidence and flagged items to a human review queue",
        ],
        process_risks=[
            LLMProcessRisk(
                type="OPERATIONAL",
                description="Exceptions need an owner once the happy path is automated",
            )
        ],
        unknowns=[],
    )


# One step per sentence of the description, in its own words, so the draft keeps the
# language of the description without a model.
_SENTENCE_END = re.compile(r"(?<=[.!?;])\s+|\n+")
_FAKE_MAX_STEPS = 20
_NAME_LENGTH = 200


def _sentences(text: str) -> list[str]:
    parts = (part.strip().rstrip(".!?;").strip() for part in _SENTENCE_END.split(text))
    return [part[:_NAME_LENGTH] for part in parts if part][:_FAKE_MAX_STEPS]


def _default_draft(request: LLMDraftRequest) -> LLMDraftOutput:
    sentences = _sentences(request.description) or ["Describe the first step"]
    steps = [
        LLMDraftStep(
            name=sentence,
            description="",
            responsible_role="",
            tools=[],
            input_description="",
            output_description="",
            repetitiveness="UNKNOWN",
            rule_clarity="UNKNOWN",
            input_type="UNKNOWN",
            integration_readiness="UNKNOWN",
            requires_human_judgement=False,
            requires_human_approval=False,
            handles_sensitive_data=False,
            criticality="UNKNOWN",
            problems=[],
        )
        for sentence in sentences
    ]
    return LLMDraftOutput(
        verdict="BUSINESS_PROCESS",
        process_name=sentences[0],
        process_description=request.description[:2000],
        steps=steps,
    )
