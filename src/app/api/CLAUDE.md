# API

Thin FastAPI routes: validate the contract, call a service, return a schema. Business decisions live in `services/` and `domain/`.

## Read

- `docs/adr/0003-separate-domain-contracts-persistence.md`
- `docs/adr/0016-nextjs-at-the-root-from-2-0-0.md`: the API answers under `/api` only

## Rules

- Services come in through `dependencies.py`.
- Errors are `AppError` subclasses from `core/errors.py`; `main.py` turns them into `{"detail", "code"}` responses. Domain validation errors become 422.
- Analysing a step flagged as sensitive needs `confirm_sensitive=true`; without it the service raises a 409.
- Routers are mounted under `/api` only (ADR 0009, ADR 0016, RS-80): the root belongs to the Next.js client, which Nginx serves. The schema documents each path once, relative to its `servers` entry `/api`. Docs live at `/api/docs`, and `/docs`, `/redoc` and `/openapi.json` answer 301 there. The API serves no client files.
- `frontend/openapi.json` is the contract the Next.js client generates its types from. After changing a route or a schema, run `uv run python scripts/export_openapi.py`, then `corepack pnpm api:types` in `frontend/`. `tests/unit/test_openapi_contract.py` fails until the contract is regenerated, and the `frontend` job fails until the types are. The committed contract carries a fixed `info.version`, so release-please never rewrites it; the live `/api/openapi.json` reports the release.
- A route that a visitor's step goes through records its usage event after its service succeeds, through `UsageServiceDep` (ADR 0020, RS-114): creating a process, loading a demo, running an analysis, adding an override, viewing or downloading a blueprint. A failed request counts nothing, and a demo's own process and analysis never count as the visitor's.
- On the public demo, every API answer gives a browser without a valid `apd_visitor` cookie a new random id (ADR 0019, RS-110): `get_visitor_id` in `dependencies.py`, set on the `/api` router, passes a plain `UUID | None` to the services. Creating a process and loading a demo record it, and `GET /processes` lists only that visitor's processes. Access by id ignores it, no response body holds it, and with `public_demo=false` it is `None`, no cookie is set and the lists hold every process.
- `GET /portfolio` goes through `PortfolioService` (PDR 004, RS-112): the visitor's processes on the public demo (every process otherwise), each with the current state stored with its latest analysis, summed by `domain/portfolio.py`. Editing a process changes the overview only once it is analysed again. Money and hours are Decimal strings, shares are presented by `present_shares` so they add up to exactly 1, and no field comes from the LLM.
- `/api/meta` tells the client the version and whether this is the public demo (banner).
- Loading a demo goes through `DemoService`: demos in `app/demo/` with `assumptions` also get a first analysis, never with the LLM (RS-89). Reductions there are keyed by step name.
- `POST /process-drafts` goes through `DraftService` (RS-98): the LLM drafts steps with the traits of a template from a description, and nothing is stored. While `process_drafts_enabled` is false (the default, ADR 0017) the `require_process_drafts` dependency answers 404 before the body is read. A provider failure or an answer that breaks the contract answers 503 `draft_unavailable`, so the client falls back to the manual form. A description the model calls not a business process answers 422 `not_a_process` with a fixed reason and no steps (RS-100). Email addresses are masked before the provider, and the single `process_draft` log record holds counts and a status, never the description (ADR 0017). No usage event is recorded for drafts.
- `/api/process-templates` serves `app/catalog/` through `TemplateService`, one JSON file per sector named by its id (RS-95). Templates hold only `StepTraits`: never minutes, rates, executions or an hourly cost, because the person types every number. `tests/unit/test_catalog_files.py` fails if one appears. The sectors and the sources of their processes are described in `docs/design/catalog.md` (RS-97, RS-124).

## Verify

```bash
uv run pytest tests/integration/api tests/unit/test_openapi_contract.py
```
