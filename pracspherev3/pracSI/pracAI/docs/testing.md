# Testing

## Backend (pytest)
```powershell
cd D:\pracspherev3\pracSI\pracAI\backend
.\.venv\Scripts\python -m pytest -q
# against PostgreSQL (creates/drops tables in that database):
$env:TEST_DATABASE_URL = "postgresql+psycopg://user:pass@127.0.0.1:6361/pracai_test"; .\.venv\Scripts\python -m pytest -q
.\.venv\Scripts\alembic check
```
Today: **73 tests** (2026-10-30), about 50 s. PracAuth and PracHub are replaced in-process; the model is the
in-process fake (`LLM_FAKE_ENABLED=true`) or a recording `httpx.MockTransport` per provider kind (`tests/helpers.py`
`Recorder`); no network is used and no model server is needed.

| File | Covers (spec 08) |
|---|---|
| `tests/test_platform.py` | template: sign-in gate, levels, audit + outbox, events, service keys, Hub client |
| `tests/test_pracai_scaffold.py` | identity, manifest nav, `/api/modules` + `/api/meta` |
| `tests/test_routing.py` | 1-8 and every refusal path: defaulted class, personal_sensitive never external (also when the local server times out; call-time guard), tenant flag / DPA, no-training, locality of a `local_openai` kind on a public host, policy cannot loosen, local-only policy, empty allowed set sends nothing, task class not allowed, min class, pinned-model refusal message, budget, injection text |
| `tests/test_vault.py` | 9-16: store/mask/dedupe, Aadhaar last 4 + Verhoeff, reveal reason + audit + outbox + no-store, scoped service reveal, pracMDOCR wire format + release, rotation (old key removed after rewrap), credentials refused, crypto-shred, api_key never revealed, log + DB scan |
| `tests/test_redaction.py` | 17-18: placeholders consistent, restore + mangled/unknown warnings, external payload has no raw values, stored text redacted (external and local), vault tokens -> masks, preview |
| `tests/test_tasks.py` | 19-23, 28-29, 31: six seed tasks + examples valid, run-examples on the fake, retry then success, output_invalid, invalid_input without a model call, versions frozen/publish/copy, `/api/extract` with tokens, aliases, async on the worker, run visibility, usage = sum of runs, retention purge |
| `tests/test_gateway.py` | OpenAI-compatible adapter (json_schema, usage), provider admin (masked key, evidence), provider test/unhealthy, worker claim, log masking filter |

Not covered yet: knowledge (25-27), consent (30), cross-tenant settings (32 partly), UI level hiding beyond the nav.

## End-to-end (Playwright)
`frontend/e2e/smoke.py` against the dev stack (`docs/setup.md`): Playground run on the fake model, a personal_sensitive
request pinned to an external model refused with a clear message, vault reveal with reason and the access-log row,
Runs list and detail, Routing matrix, Usage, Tasks run-examples. Screenshots in `D:\tmp\pracai-shots\`.

## Frontend
```powershell
cd D:\pracspherev3\pracSI\pracAI\frontend
npm run build      # tsc --noEmit + vite build
npm test           # vitest: 25 tests across 4 files, verified 2026-11-08
```

## Frontend confidential-work verification, 2026-11-08

`npm test`: **25 passed across 4 files**. `npm run build`: **passed**, including
TypeScript checking; the existing bundle-size warning remains. DOM/API fixtures
verify complete synthetic PAN output, automatic selected-client/personal_sensitive
requests, unassigned-client execution denial, friendly client search, queued-result
polling, task-input reset, logout and person/client-switch cleanup, discarded late
responses, run-detail cache eviction on 404/503, and knowledge-answer cleanup on
permission loss. Session API tests cover delayed bodies, refresh and old-401 races.
Raw operation inputs/results do not enter the query mutation cache. These are
synthetic DOM/API tests, not a live deployed PracAuth/Vault browser end-to-end test.

## Mockscreens

Static HTML in `mockscreens/`, opened directly in a browser. PNGs at 1440x900 were rendered with Python Playwright
(Chromium) from the HTML files.

## Repository-routing diagnostic privacy (SEC-06, 2026-11-06)
`tests/test_repo_ai_routing.py` includes a subprocess regression: a temporary synthetic environment setting causes an intentionally failing pytest child; its output must retain path, line and finding kind without the source setting or sentinel value. Production assertions discard raw scanner source text before pytest introspection. Run the synthetic test separately from the real repository assertion; the latter remains a failing check while repository findings exist. No root scanner/allowlist changes are made.


## Client-original verification, 2026-11-06

Latest full backend command `python -m pytest -q --tb=short`: **149 passed,
14 skipped, 1 failed**. The failure is the existing repository routing scanner
finding a model API key setting in `pracROC/.runtime/backups/20261005-181916/original.env`;
its value is not recorded and the test is not suppressed. The 14 skips are retired
pracAI Vault route tests (Vault moved to PracSIVault), not new confidential-path skips.

Focused new tests: `test_client_processing.py`, `test_client_knowledge.py`,
`test_client_selector.py`, `test_agent_chat.py`; legacy fixtures now supply actual
person/client context and verify original local values instead of masking-only
responses. Focused latest KB/processing/MCP/legacy knowledge run: **47 passed**;
selector/core/chat/consent run: **43 passed**. Source verification includes full
PAN, cross-client denial, service impersonation, token resolution, current grant,
async expiry/revocation, encrypted inline results, scoped retrieval, tool history,
finish_reason length, credential/policy/postal fields, Aadhaar field-only restriction,
twelve-digit bank account preservation, encrypted KB search and key rotation.

Fresh temporary SQLite upgrade from 0001 through 0004 and `alembic check` both
passed with no drift. This does not certify migration of existing production rows.
No production data or configuration was modified. Real pinned 0.6B direct-model
smoke is plumbing evidence only; actual facade smoke and frontend checks are
reported separately, and do not establish CA accounting accuracy.

## Backend KB authority review, 8 November 2026

`test_client_knowledge.py` now covers encrypted expiring ingestion delegation,
denial before extraction/embedding on revoked or expired authority, rollback after
revocation or actual scope change during embedding, actual-person audit identity,
confidential effective PATCH/document metadata, upload filenames, benign public
PDF preservation and private PDF rejection before indexing, nonclient-to-client
scope changes, final retry reauthorisation, legacy-unbound collection/document/
chunk/class read denial, and fixed document source provenance. Earlier KB/core
focused checks overlap these tests and must not be added to a full-suite count.
Final post-review full backend command `python -m pytest -q --tb=short` finished
**173 passed, 14 skipped, 1 failed in 310.36 seconds**. The sole failure is the
unchanged root scanner backup finding described above, with path/line/kind-only
diagnostics. All new KB regression cases passed; no failure/skip was added to hide
a confidential path. An independent final legacy/provenance subset passed 5 tests.
Source compilation passed. This is not a green full suite while that scanner
finding remains unresolved.

Independent isolated PostgreSQL migration upgrade through 0004 and Alembic check
passed, in addition to the SQLite check. It used a test-owned database/network and
read-only source/config mounts without production env files; cleanup was verified.
This tests schema creation/drift, not a rewrite of legacy production plaintext.

Saved actual-facade real-model verification: **1 pytest test, eight checks, five
real HTTP model calls**. Raw/token exact PAN, tool continuation, unassigned/expired
pre-inference denial, mid-inference revocation withholding and private-log omission
all passed. The person/client authority was synthetic; inference used pinned
Qwen 0.6B and llama.cpp without a model MockTransport. Runtime/evidence and cleanup
are recorded in `C:\Users\Administrator\.cache\pracsi-model-verification\verification-evidence.md`.
No production model selection was made, and this is not CA accuracy or live
deployed PracAuth/Vault end-to-end certification.
