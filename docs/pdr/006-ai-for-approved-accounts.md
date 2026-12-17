# PDR 006: The AI on the public demo is for approved accounts

**Status:** proposed · 2026-12-17 · amends PDR 001 (non-goal "No authentication"), PDR 002 and RU-09 (what a visitor tries without signing up) and PDR 004 (non-goal "Accounts and sign-in")

## Problem

Every visitor of the public demo spends the API budget today: each analysis asks the LLM for an interpretation, within a daily quota shared by everyone (ADR 0008, RS-61). AI drafts (RU-14, RS-98) would add free text from strangers to that bill, and they are built and switched off (`process_drafts_enabled=false`) until their guardrails exist (ADR 0017). A shared quota caps the cost but not who spends it: one stranger can use up the day for everyone, and the maintainer cannot tell a recruiter trying the product from a script. The Product Owner decided that only people who create an account and whom the maintainer enables by hand may use the LLM.

## Decision

Block B20, "AI access", under a new epic RU-16. Drafts stay off on the public demo until its items and RS-101 merge.

- **The deterministic product stays anonymous.** A visitor without an account still creates processes, starts from a template, loads a demo and runs an analysis with every figure, score, recommendation, business case and blueprint. RU-09 holds for all of that.
- **Every use of the LLM needs an approved account.** The interpretation of an analysis and the drafts of RU-14 both run only for a signed-in account that the maintainer approved. Without one, the analysis comes back complete and says that the AI interpretation is for approved accounts, with a way to ask for one; "Describe it in your words" says the same and still offers the catalog and the manual form.
- **Sign up with an email and a password.** The demo sends no email: there is no confirmation link and no reset by email. The maintainer checks the address when approving, and a forgotten password is solved by deleting the account and signing up again.
- **The maintainer approves by hand, on the server.** A command lists the pending requests and approves, revokes or deletes an account. No web page or HTTP route administers accounts.
- **An account grants the LLM and nothing else.** Process lists stay scoped by the anonymous cookie (ADR 0019), every process is still purged after 24 hours, and a process stays readable by anyone with its link. Accounts are kept until the person asks to delete theirs or the maintainer deletes it.
- **The limits stay, and one is added.** The daily LLM quota of analyses, the daily draft limit, the per-minute rate limits in Nginx and the personal data warning of RS-101 all remain. Each approved account also has its own daily limit, so one account cannot use up the day for the others.
- **Outside the public demo nothing changes.** A local install, the tests, CI and the e2e walkthroughs run the LLM path with no account, as today.

## Success criteria

- On the public demo, no request without an approved account reaches the LLM provider or spends quota, proven by integration tests with a provider that fails when called.
- A visitor without an account understands, on Results and on "Describe it in your words", why the AI is off and how to ask for it, without losing any figure.
- The maintainer sees a pending request and approves it over SSH in under a minute.
- Turning on drafts on the public demo needs no other change than `process_drafts_enabled=true`.

## Non-goals

- Password reset, address confirmation or any other email.
- Sign in with GitHub, Google or another identity provider.
- Roles, teams, organisations, billing or paid plans.
- Processes owned by an account, kept after the purge, or private to it.
- Self-service approval, invite codes or a waiting list shown to visitors.
- A web page for the maintainer.

## Consequences

- Four backlog items: sign up and sign in (RS-125), approval on the server (RS-126), the account gate in front of the LLM (RS-127), and RS-101 rewritten as the limits and the warning for approved accounts. RS-101 stays in B14 because drafts wait for it; the others form B20.
- The demo keeps personal data past 24 hours for the first time: an email address and a password hash per account. `SECURITY.md` and the runbook say what is kept, for how long and how to ask for deletion.
- With RS-127, the README tour ("No installation or sign-up required", "tick Enrich with the LLM") says that the AI steps need an approved account, while the rest of the tour needs none.
- How accounts, sessions and the gate are built is in ADR 0024.
- New screens (sign up and sign in) follow the design process of ADR 0013 before any code.
