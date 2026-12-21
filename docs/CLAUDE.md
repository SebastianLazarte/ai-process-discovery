# Docs: decisions and requirements

Stable reference for the whole repo. Code changes read from here; this folder changes only when a decision or a requirement does.

| Folder or file | Holds |
|---|---|
| `adr/` | Technical decisions |
| `pdr/` | Product and scope decisions |
| `requirements.toml` | Product backlog: Product Goal, epics (`RU-nn`) and backlog items (`RS-nn`), one GitHub issue per RS |
| `runbook/` | Operating the production demo |
| `design/` | UX and UI specs for the Next.js client, numbered in the order of ADR 0013: brief, discovery, wireframes, foundations, components, usability. The parity screens took `web/` as spec instead (ADR 0015); it is in git history at tag `v1.5.0`. `catalog.md` describes the process template catalog and the sources of each sector (RS-97) |

## Decision index

| Doc | Decision | Status | In the code |
|---|---|---|---|
| PDR 001 | MVP scope; "no hosted deployment" amended by ADR 0008, "No RAG" by PDR 005, "no authentication" by PDR 006 | accepted; target user amended by PDR 002 | Built: the whole workflow runs with the fake provider and no key |
| PDR 002 | Product Goal (portfolio demo), roles and Scrum backlog | accepted | Built: the demo is live on 2.0.0; the backlog follows the format |
| PDR 003 | Analysis dashboard on Results (B15) and what-if scenarios (B16), after B14; SVG charts from API series, no chart library | proposed 2026-10-26; amends the design brief (figures) | Not built; designed in `design/01-discovery.md` and `design/02-ia-wireframes.md`, milestones B15 and B16 in `scripts/bootstrap_github.py`; epic approved and written in the PDR, renumbered RU-16 on 2026-11-03 because RU-15 went to B17 (ADR 0018), and RU-17 on 2026-12-17 because RU-16 went to B20 (PDR 006); it enters `requirements.toml` with the first B15 items |
| PDR 004 | Portfolio overview on Home (B18): monthly hours and cost of this browser's processes from their latest analyses, partial totals that say so, one bar per process; after B17, before B15 | accepted 2026-11-03; accounts amended by PDR 006 | Built (block B18, RS-110 to RS-113 under RU-02): the visitor cookie of ADR 0019, `domain/portfolio.py`, `GET /portfolio` and the band at the top of Home (`components/portfolio-band.tsx`); designed in `design/01-discovery.md` and `design/02-ia-wireframes.md` |
| PDR 005 | Drafts of RU-14 grounded in the sector catalog through retrieval (RAG over the catalog only); every drafted step names its catalog source or says none was close; amends PDR 001's "No RAG" | proposed 2026-11-08 | Partly built: the ranking (RS-116) and the embedder with the catalog chunks (RS-117); how in ADR 0021; RS-116 to RS-122 under RU-14 (block B14), the last two after RS-98 and RS-99 |
| PDR 006 | Every use of the LLM on the public demo (analysis interpretation and drafts) needs an account with email and password that the maintainer approves by hand; the rest of the product stays anonymous; the account grants the LLM only, lists and purge unchanged; amends PDR 001, PDR 002 and PDR 004 | proposed 2026-12-17 | Not built; how in ADR 0024; block B20 under RU-16 (RS-125 to RS-127) and RS-101 in B14. Drafts stay off until all four merge |
| ADR 0001 | Python computes every number, the LLM only interprets; authority order | accepted | Built |
| ADR 0002 | SQLite locally, PostgreSQL in CI, `ExactDecimal`, no migrations yet | accepted; migrations amended by ADR 0008 (Alembic from RS-59) | Built |
| ADR 0003 | Domain, contracts and persistence are separate models | accepted | Built; enforced by `tests/unit/test_boundaries.py` |
| ADR 0004 | `LLMProvider` protocol, fake by default, Anthropic first, versioned prompt | accepted | Built |
| ADR 0005 | Streamlit as a REST client | replaced by ADR 0007 from 1.2.0; retired in 2.0.0, Streamlit removed (RS-80) | Removed in 2.0.0 |
| ADR 0006 | GitHub Flow, required checks, release-please, release authorship | accepted; required checks amended by ADR 0009 and ADR 0023, supply chain by ADR 0010, coverage minimum by ADR 0011 | Built, except the approval of the `production` environment, which does not exist yet (see ADR 0008) |
| ADR 0007 | Vanilla web client served by FastAPI | replaced by ADR 0009 from 2.0.0; `web/` removed (RS-80) | Removed in 2.0.0; in git history at tag `v1.5.0` |
| ADR 0008 | Public demo on the maintainer's VPS (block B11, RS-59 to RS-68) | accepted; layout amended by ADR 0009, process lists scoped per visitor by ADR 0019, daily usage counters kept after the purge by ADR 0020, the LLM reserved for approved accounts by ADR 0024 | Built and live. The `deploy` job of RS-67 is built but inactive until the `production` environment, its secrets and `DEPLOY_ENABLED` exist; releases deploy by hand with `deploy.sh` |
| ADR 0009 | Next.js frontend as a separate service, API under `/api` (block B12, RS-69 to RS-80; RS-91 to RS-94 split from RS-74 to RS-76) | accepted; dependencies amended by ADR 0013, migration and rollback by ADR 0016, CI scope by ADR 0023 | Built (2.0.0) |
| ADR 0010 | Dependency updates: grouped minor and patch after a cooldown, majors planned, Python version fixed, Node and PostgreSQL majors ignored | accepted | Built (`.github/dependabot.yml`) |
| ADR 0011 | Automated quality gauntlet: mutation testing on the domain, property-based tests, complexity limits, coverage 95 % | accepted 2026-10-22 (proposed 2026-10-15); completed by ADR 0012 | Built; the refactors guided by surviving mutants (RS-83 to RS-88) are open |
| ADR 0012 | Test quality standard: ISO/IEC/IEEE 29119-4 techniques, ISO/IEC 25010 evidence map, marked requirement traceability, LLM eval dataset with task success rate and cost | accepted | Partly built: the `req` marker, `tests/unit/test_traceability.py` and the CI matrix (RS-103), enforced for B11 and B12; the other blocks and the LLM eval dataset are open |
| ADR 0013 | Design system: tokens in CSS as source of truth, light and dark by system setting with a cookie toggle, WCAG 2.2 AA, Penpot and Claude Design as free tools | accepted 2026-10-22 (proposed 2026-10-16); navigation and themes amended by ADR 0014, design process by ADR 0015 | Partly built: `tokens.css`, Tailwind v4, Inter, jsx-a11y and axe in e2e. Not yet: the light theme with its cookie toggle, and the per-screen design process, which applies to new screens such as those of B14 |
| ADR 0014 | Keep the look of the vanilla client: its sidebar and its exact dark palette as tokens, light theme later | accepted; navigation and surfaces amended by ADR 0018 | Built; the light theme is later work |
| ADR 0015 | The parity screens (RS-74, RS-91, RS-75, RS-92, RS-76, RS-93, RS-94) take `web/` and their criteria as spec, with no wireframes | accepted | Built (2.0.0) |
| ADR 0016 | Next.js at `/` from 2.0.0 with no public `/app/`, `/ui/` answers 301, one version per service on the server, change through working states | accepted | Built; the server switched S0 to S2 on 2026-10-21. Root `/docs`, `/redoc` and `/openapi.json` answer 301 to `/api/...` |
| ADR 0017 | Accepted risk of AI-drafted processes (B14): the verdict in the same answer stops honest misuse and not an attacker; the schema, the limits, masked emails and logs without text hold against one; when in doubt, draft; drafts use the analysis model | accepted 2026-12-17 (decisions of PR #199); who may call the LLM amended by ADR 0024 | Built with RS-98 and RS-100: `POST /process-drafts`, `llm/redaction.py`, the verdict and limits in `LLMDraftOutput`, the injection corpus in `tests/fixtures/draft_injections.json`. Drafts stay off (`process_drafts_enabled=false`, reported by `/meta` since RS-106, which hides "Describe it in your words" on Home) until RS-101 and RS-125 to RS-127 merge (ADR 0024). The review of RS-99 (`components/draft-start.tsx`) marks every suggested value with the AI badge until it is kept or changed, and opens the manual form with the reason when the AI cannot draft |
| ADR 0018 | Graphite: the dark identity of ADR 0014 with elevation instead of borders, one filled primary action, the answer first on Results, an icon rail inside a process, own SVG icons | accepted 2026-11-03; amends ADR 0014 | Built (block B17): tokens and primitives (RS-104), the full sidebar on Home and the icon rail inside a process (RS-105), Home with three ways to start (RS-106), Results with the answer band and provenance chips (RS-107), the other screens of a process (RS-108), the slim demo banner, empty states with a way on and skeletons the size of the content (RS-109) |
| ADR 0019 | Anonymous `apd_visitor` cookie on the public demo scopes the process lists to the browser that created them; access by id unchanged, never a credential | accepted 2026-11-03; amends ADR 0008 (what the demo shows); a second cookie, `apd_session`, added by ADR 0024 | Built with RS-110: the cookie in `api/dependencies.py`, `processes.visitor_id` by migration 0004, `GET /processes` scoped on the demo |
| ADR 0020 | Aggregate daily usage counters (day, event, count) that outlive the purge, recorded at the route after success, read with `python -m app.usage` on the server only | accepted 2026-11-07; amends ADR 0008 (what the demo keeps) | Built with RS-114 (block B19, RU-10): `UsageServiceDep` at the routes, the counters kept by the purge, `python -m app.usage` |
| ADR 0021 | Retrieval over the catalog: `Embedder` protocol in `src/app/retrieval/`, fake by default and Voyage (`voyageai`) first, one chunk per step with its process in front, offline index per model checked by a catalog hash, pure ranking in the domain with a threshold, `grounded_on` checked by Python, recall@3 and MRR on a gold set | proposed 2026-11-08; completes PDR 005 | Partly built: RS-116 to RS-119 provide ranking, the fake embedder, the checked index and offline gold-set evaluation (see `design/retrieval-evaluation.md`). RS-120 (Voyage) and RS-121 to RS-122 (grounding) remain open |
| ADR 0022 | Claude as co-author: one exact `Co-Authored-By: Claude <noreply@anthropic.com>` trailer, no model name, no footer | accepted 2026-11-09; changes hard rule 8 and RS-102 | Built: `scripts/check_ai_credit.py` allows that line only |
| ADR 0023 | CI runs `frontend`, `test-postgres`, `docker` and `e2e` only when the changed files can affect them; a `changes` job classifies the diff with `scripts/ci_changes.py`, skipped jobs satisfy required checks, `main` runs everything | accepted 2026-11-18; amends ADR 0006 and ADR 0009 | Built with RS-123 |
| ADR 0024 | Approved accounts gate the LLM: `accounts` with a `hashlib.scrypt` hash and no email sent, `apd_session` cookie with a hashed token, approval with `python -m app.accounts` on the server and no admin route, `llm_requires_account` (true on the demo) skips the provider with `error_kind=account_required` or answers 401 or 403 to a draft, a per-account daily limit | proposed 2026-12-17; completes PDR 006; amends ADR 0008, ADR 0017 and ADR 0019 | Not built; RS-125 to RS-127 (B20) and RS-101 (B14) |

Adding or changing a decision updates this index, and the routing table in the root `CLAUDE.md` when it opens a new area. "In the code" says what is built today, so an accepted decision that is not built never reads as done.

## When a record is needed

- ADR: a new dependency, a reversed decision, or a change to a hard rule.
- PDR: a change of product scope, audience or non-goals.

## Writing an ADR

- File `adr/NNNN-kebab-title.md` with the next free number.
- Heading `# ADR NNNN: Title`, then `**Status:** accepted · YYYY-MM-DD`, with "replaces" or "amends" when it does.
- Sections: Context, Decision, Consequences, Alternatives rejected; How to revert when useful. Decision first, short.
- An accepted record is never rewritten. A new one replaces or amends it, and the old one gets its status updated.

## Scrum (PDR 002)

The maintainer is the Product Owner and writes and approves the stories. An agent may propose a story, criteria or an estimate, marked as a proposal, and never adds one to the file without the Product Owner's approval.

| Scrum | Here |
|---|---|
| Product Goal | `[product] goal` |
| Epic | `[user_requirements.RU-nn]`: `name` and a story (`as_a`, `i_want`, `so_that`) |
| Backlog item | `[[requirement]]` `RS-nn`: a user story or an enabler, one GitHub issue |
| Release | `block` B0 to B20, one milestone each |
| Sprint | One week from `first_sprint`; the Sprint field on the GitHub Project board |

- **Definition of Ready**: a story (`as_a` from `roles`, `i_want`, `so_that`) or an enabler with a clear title; at least one Given/When/Then criterion; `points` in 1, 2, 3, 5 or 8 (split anything larger); `priority` must, should, could or wont; a `rank`; approved by the PO. Only Ready items enter a sprint.
- **Definition of Done**: a pull request with a Conventional Commits title that closes the issue, one marked test per criterion (`@pytest.mark.req("RS-nn", criterion=n)`, or a frontend test title that starts with `RS-nn.n:`; ADR 0012, RS-103), required checks green, docs and the area's `CLAUDE.md` up to date, squash merged into `main`.
- Status and sprint live in GitHub (issue state and the Project board), never in the file.

## requirements.toml

- `[product]` holds `goal`, `sprint_days`, `first_sprint` and `roles`.
- Each `[[requirement]]` has `id`, `ru`, `block`, `area` and `title`. A refined item adds `kind`, the story fields when it is a story, `points`, `priority`, `rank` and `[[requirement.criteria]]` with `given`, `when` and `then`. An item delivered before refinement keeps its `acceptance` list instead.
- `tests/unit/test_requirements_file.py` checks contiguous ids, that every item traces to an epic and a release, that each item has either `acceptance` or `criteria`, that refined items meet the Definition of Ready with unique ranks, and that every epic and role is used. A new block widens that test.
- `scripts/bootstrap_github.py` turns the file into issues (epic, story, criteria, priority label), milestones and the Project board with Points and Priority fields, and can be re-run. `--sync` rewrites existing issues to match the file and keeps ticked criteria; run it with `--dry-run` first. The board needs `gh auth refresh -s project`.
- The board's Sprint field is created once by hand: Project settings, New field, Iteration, name `Sprint`, start on the `first_sprint` date, duration 1 week.

## Style

English, hard rule 6 (no em dash, no "it's not X, it's Y"). The runbook uses placeholders (`<domain>`, `<vps>`), never real hosts or secrets.

## Verify

```bash
uv run pytest tests/unit/test_requirements_file.py
```
