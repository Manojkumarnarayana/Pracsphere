# Testing

```powershell
cd D:\pracspherev3\pracSI\PracSIVault\backend; .\.venv\Scripts\python -m pytest -q
cd D:\pracspherev3\pracSI\PracSIVault\backend; .\.venv\Scripts\alembic check
cd D:\pracspherev3\pracSI\PracSIVault\frontend; npm run build; npm test
```
- `tests/conftest.py`: SQLite file DB per run (or `TEST_DATABASE_URL` for PostgreSQL), in-process fake PracAuth
  (`app/vendor/pracauth_client/testing.py`), fake PracHub (`tests/fake_hub.py`). Test keys only; no real secrets.
- `npm run build` runs `tsc --noEmit` then `vite build`; `npm test` runs vitest (`src/sso.test.ts`,
  `src/components/ui/tones.test.ts`).

## What the backend tests cover (48 test functions, 2026-11-03)
| File | Covers |
|---|---|
| `test_vault.py` (22) | secret encrypted and never in responses or audit; unknown party refused; OTP seed refused, Aadhaar kept last 4; use is not view; admin manages sharing but cannot see by rank; personal items private; level grants; version bump and rotation clear; party view; the download-acknowledgement flow end to end; agent blocked without `use` or when off; action whitelist; sensitive action needs another approver; denied request gets no lease; revoke after approval stops the use; lease expiry; offboarding; encrypted document upload; pii token API (pracMDOCR and pracBrowser shapes, masks never return values); master key rotation |
| `test_pracagent_bridge.py` (6) | MCP tools used by the PracAgent Lite vault plugin; the lease never reaches the model |
| `test_platform.py` (16) | template: sign-in gate, levels, audit + outbox, manifest, service keys, hub client |
| `test_launcher.py` (3) | `/api/launcher` app grid |
| `test_pracauth_recheck.py` (1) | live PracAuth re-check of long-lived credentials |

## Rules for tests
- Every test that handles a secret asserts the value is absent from responses, audit rows, outbox and logs.
- Never use real client credentials or identity documents in fixtures.

## Gaps
- PostgreSQL concurrency test for `POST /api/agent/leases/redeem` (row lock; SQLite ignores `FOR UPDATE`).
- No Playwright UI smoke test yet.

## CLT regression suite
Run `python -m pytest -q tests/test_client_access.py tests/test_confidential_visibility_verification.py` plus full backend checks. New business-value tests assert originals for authorised employees, deny unassigned/other-tenant and stale identities, preserve scoped audit evidence without raw text, and exercise legacy storage repair. `test_postgres_lease_concurrency.py` requires an isolated PostgreSQL TEST_DATABASE_URL; skip on SQLite is explicit, not a concurrency success. Frontend ClientRecords DOM/session/cache checks are added in the frontend subphase.
