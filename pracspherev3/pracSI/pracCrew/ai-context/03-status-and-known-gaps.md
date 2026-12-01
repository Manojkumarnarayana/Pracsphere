# Status and known gaps

**2026-11-20: v0.1 built.** Backend (52 tests, SQLite and PostgreSQL 16; 9 added after an independent review, all fixed), Alembic `0001_initial`, frontend (build + 9
tests), dev fake stack with a demo model, UAT walk-through in a browser (create member, key, test, activate, assignment,
question, answer, review by another manager).

**2026-11-20: model per member.** Local (pracAI's Qwen) or API model (Claude, OpenAI, in pracAI), migration
`0002_member_model`, 56 backend tests; pracAI and pracMCP changed with it (agent chat `context.data_class`, external
connections allowed for chat).

## Known gaps
- Live run against the real pracMCP + pracAI on the host needs a connection created and approved in PracMCP by Sai
  (local model, personal_sensitive, apps incl. pracai), see `docs/runbook.md`.
- No write-back to PracWorkOS (Q-05); no notifications outside the app; no schedules or triggers.
- Golden-task evaluation per role on the real local model is not automated yet (run by hand from the runbook).
- Small CPU models may need several rounds per step; limits default to 30 rounds per assignment.
- Functional test 20-11-2026: all findings fixed (see the decisions log). Not covered by automated tests: the job picker and
  the advisory warnings in the New assignment form (checked by type-check and build only).

- 2026-11-20 (prod1 PR-01, E2E1 D-J10-01): `PRACAUTH_TENANT_ID` is required outside `APP_ENV=local|test`; the API refuses to start
  without it (unset `APP_ENV` counts as production). Still open: a removed PracAuth grant keeps working until the access token
  expires (PracAuth `ACCESS_TTL`, 10 minutes by default); a live re-check needs a scoped PracAuth introspection credential
  (PracAuth spec 09, prod1 PR-01), not the PracAuth admin key.
