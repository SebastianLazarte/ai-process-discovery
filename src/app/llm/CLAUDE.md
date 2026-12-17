# LLM layer

The contract with the model and its adapters. Services depend on the `LLMProvider` protocol in `provider.py`, never on an SDK.

## Read

- `docs/adr/0004-provider-agnostic-llm-anthropic-first.md`
- `docs/adr/0001-deterministic-first-analysis.md` (what the model may and may not decide)
- `docs/adr/0017-accepted-risk-of-ai-drafted-processes.md` (guardrails of AI drafts)

## Rules

- Hard rule 2: `LLMAnalysisOutput` in `schemas.py` has no field for hours, cost, score, savings, payback or ROI, and rejects extra fields.
- Hard rule 2 for drafts (RS-98): `LLMDraftOutput` holds the qualitative traits of a catalog step (`LLMDraftStep` has the fields of `StepTraits`) and no numeric type at all; `FORBIDDEN_DRAFT_FIELDS` adds minutes, rates, executions and hourly cost. The person types every figure.
- Drafts use `draft_model`, or the analysis model when it is unset or empty. The description reaches the model between `<description>` tags as data; text fields follow its language and enum values stay in English. `DRAFT_PROMPT_VERSION` changes with the draft prompt.
- Draft guardrails (RS-100, ADR 0017): `verdict` says whether the description is a business process (it stops honest misuse, never an attacker); at most `MAX_DRAFT_STEPS` steps and known enum values, anything else is a schema error; `build_draft_prompt` neutralises description tags inside the text; `redaction.mask_emails` masks email addresses only. The injection corpus in `tests/fixtures/draft_injections.json` runs against the fake in CI and against the real model in `tests/provider/`.
- Hard rule 3: the model may raise a human control and never lower it; the domain enforces it in reconciliation.
- A change to the prompt updates `PROMPT_VERSION` in `prompts.py`, which is stored with each analysis.
- Full prompts are never logged.
- SDK errors map to `LLMProviderError` subclasses (timeout, invalid output, refusal, configuration), so an outage degrades the analysis instead of failing it.
- `FakeLLMProvider` stays deterministic: it is the default for the demo and CI.
- A new provider is one module in `providers/` implementing `name`, `model`, `analyze_process` and `draft_process`. The fake drafts one step per sentence of the description, so the draft keeps its language without a model.

## Verify

```bash
uv run pytest tests/unit/llm
```

`tests/provider/` calls the real API and runs only by manual dispatch of `.github/workflows/llm-contract.yml`.
