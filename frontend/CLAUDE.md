# Next.js client

The client of the demo since 2.0.0, which replaced the vanilla `web/` client (block B12): Next.js App Router, strict TypeScript, Tailwind, pnpm, Node 22. It runs as its own service at the root of the site; Nginx sends `/api/` to FastAPI and every other path here.

## Read

- `docs/adr/0009-nextjs-frontend-as-separate-service.md`: service, routing, client rules, dependencies
- `docs/adr/0013-design-system-and-design-to-code.md`: tokens, themes, accessibility, fonts
- `docs/adr/0015-parity-screens-take-web-as-spec.md`: the screens of RS-74 to RS-76 and RS-91 to RS-94 copy the behaviour and look of the same screen in `web/`, plus the criteria of their item. `web/` is gone since 2.0.0: comments that cite a `web/` file point at tag `v1.5.0` (`git show v1.5.0:web/views.js`)
- `docs/adr/0016-nextjs-at-the-root-from-2-0-0.md`: the client at `/`, `/ui/` answers 301 there
- `docs/adr/0018-graphite-modern-take-on-the-vanilla-look.md`: Graphite, the look from block B17 on: elevation instead of borders, one filled primary action, the answer first on Results, an icon rail inside a process, own SVG icons
- `docs/design/`: the brief, and the spec of any screen without a counterpart in `web/`

## Rules

- Hard rule 7, in detail:
  - The client never computes a metric. It prints the figures the API returns, and only `src/lib/format` turns them into text.
  - Only `src/lib/api/` calls `fetch`. Lint fails anywhere else. Components import from `@/lib/api`: the typed `api` client and `unwrap()`, which turns every failure into an `ApiError`.
  - `dangerouslySetInnerHTML` is forbidden everywhere, including `src/lib/api/`. Lint fails on the attribute and on a props object that carries it.
- The `style` prop is forbidden: the CSP of RS-72 blocks inline styles, and lint fails on it. Bars and scores use the native `<meter>` (`components/meter.tsx`). The cost bars of the band on Home (RS-113, PDR 004) are an SVG with a unit `viewBox` whose `rect` takes the share the API sent as its `width` attribute, so no length is computed and no style is set.
- A package that ADR 0009 or ADR 0013 does not name needs an ADR. Versions are exact in `package.json`, and a new one is at least a week old (ADR 0010).
- Colours, radii and fonts come from `src/styles/tokens.css` through semantic utilities (`bg-surface`, `text-muted`, `border-line`). The default Tailwind palette is switched off, and `src/styles/tokens.test.ts` fails on a colour literal, a palette class or a text pair below WCAG AA (ADR 0013, ADR 0014).
- Tests query by accessible role and name (`getByRole`), never by class or test id.
- End-to-end walkthroughs (RS-78) live in `e2e/` and run with Playwright against the compose stack through its edge Nginx on `:8080`, so they cross the production routes, the CSP and the fake LLM provider. Each runs twice, at 1280 px and at 375 px, and every page on the way runs axe: a serious or critical WCAG violation fails it (ADR 0013), and so do a CSP violation or an uncaught error in the console (`e2e/fixtures.ts`). Steps query by role and name as the component tests do. A new screen on a critical path joins a walkthrough.
- Component tests render with `renderWithProviders` (`src/test/render.tsx`) and answer requests with `fakeApi` (`src/test/fake-api.ts`), so the real client, query cache and toast run in every test.
- Option lists live in `src/lib/format/options.ts`, typed with the enums of `schema.d.ts`; `options.test.ts` compares them with `openapi.json`.
- Shared building blocks: `lib/format`, `lib/api/queries.ts` (one hook per endpoint), the primitives in `components/` (`button`, `field`, `badge`, `chip`, `icons`, `metric`, `confirm-button`, `data-table`, `dialog`, `meter`), and `src/test/fixtures.ts` for typed payloads. Use them before writing a new one. Each process section owns one view file (`steps-view`, `analyse-view`, `results-view`, `blueprint-view`, `history-view`) under the frame of `app/processes/[id]/layout.tsx`; the shared files change in small PRs, one at a time.
- A failed request through Nginx (429, 502, 504) arrives as HTML; `toApiError` turns it into a sentence (`GATEWAY_MESSAGES`), never the page.
- `openapi.json` is generated from the API (`uv run python scripts/export_openapi.py` at the root), and `src/lib/api/schema.d.ts` from it (`pnpm api:types`). Neither is edited by hand, and CI fails when either is stale. Paths are relative to the `/api` server.
- The image (RS-77): `Dockerfile` builds the `output: 'standalone'` server in stages and runs it as the `node` user on a read-only root, with its two runtime caches (`.next/cache`, `.next/server/route-cache`) on tmpfs. Server-side reads reach the API at `API_INTERNAL_URL`, read at runtime (default `http://api:8000`, the compose service). The browser calls `/api/` on its own origin, which Nginx routes in production; the `/api` rewrite in `next.config.ts` is baked in at build time, so it stays a development-only convenience. A new runtime folder (such as `public/`) needs its own `COPY` in the last stage.
- Errors (RS-71): a 422 that names fields goes to the form through `applyFieldErrors`, and every other failed request shows its message in the toast, from the query and mutation caches in `src/app/providers.tsx`. A form never shows a toast for its own field errors.

## Verify

```bash
cd frontend
pnpm install
pnpm lint && pnpm format && pnpm typecheck && pnpm test && pnpm build
```

The image, from the repository root (CI does the same in the `docker` job):

```bash
docker compose up --build --wait web
curl --fail http://localhost:3000/
```

The end-to-end walkthroughs, against the whole stack (CI does the same in the `e2e` job, and also fails when a container logs `EROFS`):

```bash
docker compose up --build -d --wait edge
cd frontend
pnpm exec playwright install chromium
pnpm e2e
```

`E2E_BASE_URL` points them at another origin that serves the client at `/` and the API under `/api/`, as the edge does. A failed run leaves a trace in `test-results/`: `pnpm exec playwright show-trace <path>`.

Without `corepack enable` (it needs admin rights on Windows), prefix each command with `corepack`: `corepack pnpm test`.
