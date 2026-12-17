# ADR 0017: Accepted risk of AI-drafted processes

**Status:** accepted · 2026-12-17 · decisions approved by the Product Owner in PR #199; who may call the LLM and when drafts turn on amended by ADR 0024

## Context

RU-14 lets a visitor of the public demo describe a process in their own words and get a draft of its steps from the LLM (RS-98). Free text from strangers reaches a paid model, so the demo needs guardrails against misuse (RS-100) and against cost and abuse (RS-101). The guardrail decisions were weighed one by one in PR #199; this record keeps the risks the demo accepts and why.

The draft is a suggestion: `POST /process-drafts` returns it and stores nothing, a person reviews it before creating the process (RS-99), the draft holds no number (hard rule 2), and visitor data is purged after 24 hours (ADR 0008).

## Decision

- **Classification in the same answer.** The draft schema has a `verdict`, `BUSINESS_PROCESS` or `NOT_A_BUSINESS_PROCESS`. When the model says a description is not a business process, the API answers 422 with a fixed reason written by the application and no steps. There is no second call to classify first.
- **It stops honest misuse, and not an attacker.** A visitor who asks for a poem, a translation or a chat gets refused. Someone who controls the answer through prompt injection can also make it claim to be a process, so the verdict is no security boundary. What holds against an attacker is below.
- **What holds against an attacker.**
  - The answer is bound to a schema with no free field: at most 20 steps, every enum value known, every text bounded by the limits of the HTTP contract, no numeric type at all. Anything else is a schema error and the API answers 503 with no steps.
  - The description reaches the model between `<description>` tags as data, and any description tag inside the text is neutralised before, so it cannot close the block early.
  - Email addresses are masked as `[email]` before the text leaves the server. Only emails: phone patterns also match invoice numbers, SKUs and dates, and a regex gives false comfort about personal data. The warning of RS-101 says so.
  - The description is at most 2000 characters, checked before the provider is called.
  - The log has counts and a status (`description_chars`, `emails_masked`, `steps`, `status`, `prompt_version`), never the description.
  - Text in the client is escaped (`dangerouslySetInnerHTML` is forbidden, hard rule 7), and a person confirms the draft before anything is saved.
- **When in doubt, draft it.** A description that names work done by an organisation, even vaguely, gets a draft. The output is bound to a step schema, so a wrong acceptance yields a few odd steps; a wrong refusal costs a real visitor their try.
- **Same model as the analysis.** Drafts use `draft_model`, or the analysis model when it is unset. A smaller model resists injection worse and drafts worse, and under the daily cap of RS-101 the saving is cents.
- **Off until the guardrails exist.** `process_drafts_enabled` is false by default and the route answers 404 while it is. The public demo turns it on only after RS-100 and RS-101 merge.

## Why the public risk is accepted

The worst case of a successful injection is a draft with misleading step names, shown only to the person who wrote the injection, never stored unless they confirm it, and deleted within 24 hours. The model has no tools, sees no other visitor's data, and cannot put a number in the analysis. The cost of abuse is capped by RS-101 (a daily draft limit counted apart from analyses, and 3 drafts a minute per client in Nginx). Against that, the demo shows the product's main idea to visitors whose process is not in the catalog.

## Consequences

- A refused description gets the same plain reason every time; the model's own words never reach the person on a refusal.
- An injection corpus in `tests/fixtures/draft_injections.json` runs against the fake provider in CI and against the real model in the manual `llm-contract` workflow.
- The verdict can be wrong in both directions. False refusals are kept rare by the "when in doubt" rule; false acceptances are accepted.
- Masking only emails leaves names, phones and other personal data in the text sent to the provider. The demo warns visitors not to enter real or personal data (RS-101).

## Alternatives rejected

| Alternative | Why not |
|---|---|
| A separate classification call before the draft | Twice the cost and latency, and an injection that fools one call fools the other |
| A smaller model for drafts | Weaker against injection, worse drafts, cents saved under the daily cap |
| Masking phones and other personal data with patterns | False positives on invoice numbers, SKUs and dates; false comfort that the text is safe |
| Refusing when in doubt | Turns away real visitors with short or informal descriptions, while an attacker still gets through |
| Returning the model's reason on a refusal | Lets an injection write the text the visitor reads |

## How to revert

Set `process_drafts_enabled=false`: the route answers 404 and "Describe it in your words" disappears from Home (RS-106).
