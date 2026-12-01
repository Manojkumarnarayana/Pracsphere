# Testing

## Backend (pytest)
```powershell
cd D:\pracspherev3\pracSI\pracBrowser\backend; .\.venv\Scripts\python -m pytest -q
# against PostgreSQL:
$env:TEST_DATABASE_URL = "postgresql+psycopg://user:pass@127.0.0.1:6381/pracbrowser_test"; .\.venv\Scripts\python -m pytest -q
```
2026-10-30: **136 tests**, about 2.5 minutes (the Playwright integration tests take about 1.5 minutes with real 1 s
pauses). PracAuth and PracHub are replaced in-process; the mock portal and the worker's live-view endpoint are started
on free local ports by the tests. Nothing talks to a real portal.

| File | Covers |
|---|---|
| `tests/test_platform.py` | sign-in gate, levels, audit + outbox, event delivery, service keys, Hub client (from `_apptemplate`) |
| `tests/test_scaffold.py` | manifest identity and nav, pacing defaults, `waiting_for_human` status |
| `tests/test_playbook_rules.py` | read-only rule against **every seed**: each read seed accepted; 17 write/sensitive mutations of each seed refused (`write_not_allowed`); the refused seed refused; structural problems; keyword list equal to pracAgentChromeEX's; remote fetch validates and caches |
| `tests/test_jobs_api.py` | intake defaults (`personal_sensitive`), purpose/params/type validation, refusal audited, service intake + idempotency + tenant, session ownership, cancel/retry, filters + summary, session create (sign-in job, masked hint, desktop kind) and revoke |
| `tests/test_checklist.py` | mark done needs a note and a manager; any order while another step failed; a download step needs its file; retry one step re-queues |
| `tests/test_privacy_live.py` | typed live-view text (a password and a captcha) reaches the page but no DB table, audit row, outbox payload or log line; live-view permissions (viewer 403, other member 403, manager ok); worker endpoint key; storage_state encrypted + key rotation; masking + HTML sanitising |
| `tests/test_webhooks_permissions.py` | unsafe webhook targets refused; results go only to the integration target (a `callback_url` in the body is ignored), retried with the same `event_id`; UI jobs send none; route level matrix; pacing floor in Settings |
| `tests/test_worker.py` | claim: one job per session, waiting job holds the session, two sessions in parallel, due time; heartbeat recovery; schedule rules, `rule_too_frequent`, missed runs run once; pacing never below 1 s; launch options have no proxy/UA/args |
| `tests/test_portal_integration.py` | **Playwright against tools/mock_portal**: session sign-in through the live view then an SRN lookup (evidence per step, password never in a snapshot); a captured download (encrypted at rest); an expired session pausing the next job at `waiting_for_human` and completed through the live view; a mid-job captcha human step. Skipped when no Chromium is installed |

## E2E (`frontend/e2e/smoke.py`)
Needs the DEV stack (docs/setup.md "Dev stack and mock portal"): dev_stack (8384/8385/8387), mock portal (8383),
API (8380), worker (8382), Vite (5381). Then:
```powershell
cd D:\pracspherev3\pracSI\pracBrowser\frontend; ..\backend\.venv\Scripts\python e2e\smoke.py D:\tmp\pracbrowser-shots
```
It signs in as the demo member, creates a session through the live view (clicks on the frame, types the fake
credentials and captcha), runs an SRN job to done, a download job (file in Downloads), expires the session on the mock
portal and completes the paused job through the live view, sets a webhook target as admin and checks a service job's
`job.done` arrives at the fake receiver, and checks that the refused submit playbook shows `write_not_allowed`.
Screenshots: `D:\tmp\pracbrowser-shots\01..15-*.png`. Each run needs a worker with free slots: a job left waiting from an
aborted run holds a slot for `human_wait_minutes` (Q-15); restart the stack with a fresh DB in that case.

## Migrations
```powershell
cd backend; .\.venv\Scripts\alembic upgrade head; .\.venv\Scripts\alembic check   # "No new upgrade operations detected"
```

## Frontend
```powershell
cd frontend; npm run build    # tsc --noEmit + vite build
cd frontend; npm test         # vitest: sign-in helpers + pracBrowser display helpers (7 tests)
```

## Docs
`backend\.venv\Scripts\python backend\tools\gen_docs.py` regenerates `docs/api-reference.md` and `docs/data-model.md`.
