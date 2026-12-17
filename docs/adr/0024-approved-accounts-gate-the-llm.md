# ADR 0024: Approved accounts gate the LLM on the public demo

**Status:** proposed · 2026-12-17 · completes PDR 006; amends ADR 0008 (who spends the API budget), ADR 0017 (when drafts turn on) and ADR 0019 (a second cookie, which is a credential)

## Context

PDR 006 puts every use of the LLM on the public demo behind an account that the maintainer approves by hand, and keeps the rest of the product anonymous. The demo has no accounts today: an anonymous `apd_visitor` cookie scopes the process lists and grants nothing (ADR 0019), and the cost of the LLM is held by a shared daily quota, Nginx rate limits and a spend limit on the Anthropic workspace (ADR 0008). The product sends no email and has no operator credential: the maintainer reads usage over SSH (ADR 0020).

## Decision

- **Accounts.** A table `accounts` holds an id, the email address (trimmed and lower-cased, unique), a password hash, a status (`pending`, `approved` or `revoked`) and the dates of the request and of the approval. Nothing else about the person. An Alembic migration adds it with the tables below.
- **Passwords with the standard library.** `hashlib.scrypt` with a random 16-byte salt per password and its parameters stored with the hash (`n=2**14, r=8, p=1`), compared with `hmac.compare_digest`. A password has 12 to 128 characters. Signing in with an unknown email still computes a hash, so the answer takes the same time. No new dependency.
- **No email at all.** Sign up answers the same `202` with the same message whether the email is new or taken, so the form does not reveal who has an account, and never creates a second account. There is no confirmation link and no reset: the maintainer checks the address before approving, and a person who forgets the password asks for the account to be deleted and signs up again.
- **Sessions.** Signing in creates a random token (`secrets.token_urlsafe(32)`) and stores only its SHA-256 hash in `account_sessions` with the account and an expiry of 7 days. The token travels in a cookie `apd_session` with `HttpOnly; Secure; SameSite=Lax; Path=/api`, never in a body. Signing out deletes the row and clears the cookie. A pending or revoked account can sign in and see its status.
- **Routes.** `POST /accounts` (sign up), `POST /accounts/session` (sign in), `DELETE /accounts/session` (sign out) and `GET /accounts/me` (email and status, 401 without a session). The routes that change state accept only `application/json`, so a cross-site form cannot post to them, and the API sends no CORS headers. Nginx rate-limits sign up and sign in in a zone `apd_accounts` at 5 requests a minute per client, and the fail2ban jail of ADR 0008 adds that zone.
- **Approval on the server.** `python -m app.accounts list [--pending]`, `approve <email>`, `revoke <email>` and `delete <email>`. No HTTP route lists or changes accounts, so the demo still has no operator credential. A sign up logs `account_requested` with the account id, so the maintainer knows to look. Delete removes the account, its sessions and its usage rows.
- **The gate.** A setting `llm_requires_account`, false by default and true in `deploy/compose.prod.yaml`. `api/dependencies.py` reads the session cookie and passes a plain `LLMAccess` value to the services, which import no FastAPI (hard rule 1). When the setting is on and the request has no approved account:
  - an analysis runs every rule and returns every figure, skips the provider, spends no quota and reports `llm_status=unavailable` with `error_kind=account_required`;
  - a draft answers 401 without a session and 403 for a pending or revoked account, before the provider is called. While `process_drafts_enabled` is false the route still answers 404 first.
  `/meta` reports `llm_requires_account` so the client can explain the gate before a request fails.
- **The limits stay in layers.** The Anthropic spend limit, the shared daily quota of analyses (`LLM_DAILY_LIMIT`), the daily draft limit and the Nginx limits of RS-101 still apply to approved accounts. A per-account daily limit (`LLM_ACCOUNT_DAILY_LIMIT`, RS-101) counts each account's analyses with the LLM and drafts in `account_llm_usage` (account, UTC day, count), with no text.
- **Accounts and processes stay apart.** A process records the visitor (ADR 0019) and never the account. Lists stay scoped by `apd_visitor`, and the purge of ADR 0008 deletes processes after 24 hours whoever created them. The purge does not touch accounts.
- **Logs.** No log record holds an email address, a password or a token: account events carry the account id only.

## Consequences

- The demo keeps personal data past 24 hours: one email address and one password hash per account, until the person or the maintainer deletes it. `SECURITY.md` and `docs/runbook/production.md` say so, and the restore rehearsal covers the new tables.
- Anonymous analyses on the demo stop reaching the provider, so the shared quota is spent only by approved accounts.
- The e2e walkthroughs run with `llm_requires_account=false` and the fake provider, as today; the gate is proven by integration tests and by a component test of each message.
- The cookie of ADR 0019 stays as it is. `apd_session` is the first cookie that is a credential, and the note on gzip compression in `deploy/nginx/apd.conf` names it.
- Three new tables, one command and one Nginx zone to keep in the runbook.

## Alternatives rejected

| Alternative | Why not |
|---|---|
| Magic link by email | An email provider, its secret and its deliverability to run for a portfolio demo |
| Sign in with GitHub or Google | Many recruiters and hiring managers have no GitHub account; a client secret, a callback and a third party in every sign in |
| `argon2-cffi` or `passlib` | A dependency for what `hashlib.scrypt` in the standard library already does with a memory-hard function |
| An admin page in the web client | An operator role and a credential on a public host, for a task the maintainer does over SSH anyway (as with ADR 0020) |
| Invite codes without accounts | A code is shared and leaks, and cannot be revoked for one person |
| Processes owned by the account and kept past the purge | Breaks the promise of the banner and widens the scope of PDR 006, which only gates the LLM |
| Gating only the drafts | The Product Owner decided that every use of the LLM needs an approved account |
| A JWT in the cookie | Cannot be revoked before it expires without a table anyway |

## How to revert

Set `llm_requires_account=false`: every visitor reaches the LLM again within the shared quota, as before this record. The account tables can stay until a migration removes them.
