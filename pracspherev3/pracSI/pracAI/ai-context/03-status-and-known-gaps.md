# Status and Known Gaps

As of 2026-10-31: **first build slice + knowledge and settings.** Requirement statuses:
`spec/02-FUNCTIONAL-REQUIREMENTS.md` (64 B, 17 P, 4 PL).

## Built and verified (2026-10-30)
- **Gateway + router** (`services/gateway/`): providers `local_openai`/`ollama` (OpenAI-compatible `/v1`), `anthropic`
  (Messages API, forced tool for the output schema), `openai`, and an in-process deterministic `fake` (dev/test,
  `LLM_FAKE_ENABLED`). Data-class matrix exactly as spec 05 s1 with fixed reason codes, call-time locality and
  personal_sensitive guards, frozen allowed list, fallback, per-provider semaphore (`model_busy`), timeouts, tokens /
  cost / latency per attempt, `usage_daily`, budget/cap blocking of external candidates, provider tests (`unhealthy`).
- **Vault**: kinds per VLT-01 (+ `date_of_birth`, which pracMDOCR sends), validators copied from pracMDOCR, masks per
  spec 05 s2.4, MultiFernet (`PII_VAULT_KEYS`, sha256-derived keys, `key_id`), HMAC fingerprints for de-duplication,
  Aadhaar last 4 only (full Verhoeff-valid or pracMDOCR's masked `XXXXXXXX1234`), scoped reveal (manager + 10-char
  reason; service `vault_reveal.<kind>`), `vault_access_log` for every reveal incl. refusals, audit + outbox
  `vault.revealed` for full reveals, `Cache-Control: no-store`, crypto-shred delete, release endpoint, `expires_at`
  purge, rewrap job + `python -m app.vault rotate`.
- **Redaction**: placeholders `[TYPE_n]` consistent per run, known entities, vault tokens (restored to masks),
  restore with unknown/mangled warnings; stored prompt/output always redacted; map never stored.
- **Tasks + runs**: six seed tasks (5 examples each) from `app/seed/tasks/*.json`, versions (copy, draft, edit,
  publish with validation, frozen), JSON Schema 2020-12 validation, retry with errors appended, fallback, `output_invalid`,
  identifier formats nulled with a warning; inline runs, async runs on the worker (input encrypted in the job row,
  result encrypted on the run); `/api/extract` with `store_in_vault`; runs list/detail/cancel; retention purge.
- **Worker** `app.worker` (pracMDOCR pattern: DB job table, `FOR UPDATE SKIP LOCKED` / SQLite conditional update,
  lease, health 8362).
- **UI**: Playground, Tasks, Models & providers, Routing policy, Vault, Runs, Usage & cost (Knowledge, Settings stay
  Planned).
- **Verified**: `pytest -q` 73 passed; `alembic upgrade head` + `alembic check` clean (SQLite); `npm run build` ok;
  `npm test` 7 passed; `frontend/e2e/smoke.py` OK (screenshots `D:\tmp\pracai-shots\01..08`).
- **Cross-app check with pracMDOCR (2026-10-30, synthetic data)**: pracAI API 8360 (dev stack, fake model) and
  pracMDOCR API 8370 with `VAULT_MODE=pracai`, `PRACAI_SERVICE_KEY` issued by pracAI (scopes `extract|tasks|vault_write|
  vault_reveal.*`), tenant `dev-tenant` on both. pracMDOCR OCR'd the synthetic DIR-3 KYC image
  (`tests/corpus/generate.py dir3_kyc_image`, real Tesseract): its vault step stored 6 tokens (din, pan,
  date_of_birth, aadhaar last 4, phone, email); all 6 resolve in pracAI's `vault_items` (tenant `dev-tenant`,
  `source_app` pracmdocr, Aadhaar without ciphertext). A pracMDOCR manager reveal of the PAN returned the value and
  pracAI wrote a `vault_access_log` row (service pracmdocr, on behalf of manager@demo.test, purpose kyc, the reason,
  job_ref = job id, mode full) and an audit row `vault.reveal`. No pracMDOCR code change was needed; its tests stayed
  green (102 passed). Script: `D:\tmp\pracai-crossapp\crossapp.py` (outside the repo).

## Acceptance test and fix pass (2026-10-31)
Playwright pass over every screen as admin/manager/member/viewer/no-access at 1440 and 375 wide. Fixed:
- Routing reason precedence (`services/gateway/router.py`): for an external candidate the data-class/tenant-policy
  reason now wins over `disabled`/`unhealthy`, so a failed health check no longer shows `unhealthy` where the matrix
  must say `blocked_personal_sensitive_local_only` (test `test_policy_reason_wins_over_unhealthy_external`).
- Deep links above the user's level (member/viewer on `/vault`, `/usage`) now show a 403 page instead of rendering
  the screen with failed API calls and a misleading empty key-rotation checklist; unknown paths show a 404 page.
- Login: when the redirect-loop guard trips it shows "Automatic sign-in was paused" + Try again (was an endless
  spinner); StrictMode no longer counts two redirect attempts per page load.
- Unhandled promise rejections from `form.validateFields()` (Playground run, Add provider, vault reveal/store);
  Playground no longer keeps a stale error after a client-side validation failure.
- Layout: vault token table overflowed under the right column at 1440 (Reveal hidden); all tables scroll
  horizontally; phones get an overlay menu (width 0 when closed) instead of an 80px rail.
- Runs: detail scrolls into view on row click; unknown/hidden run id says so (no retry on 404); empty redaction shows
  "nothing to redact". Vault masked view is no longer labelled "Revealed". Tasks detail tag colour follows status.

Not built, seen against the mocks: Runs party filter and Export CSV; header tenant chip and local-model status chip;
vault "recent reveals" filters.

## Knowledge and Settings & consent (2026-10-31)
- **Knowledge** (`services/knowledge/`, `routers/knowledge.py`): collections (class, party, retention), documents from
  JSON text/Markdown or upload (`.md`, `.txt`, `.pdf` text layer via pypdfium2; PDF kept encrypted), ingestion checklist
  extracted / chunked / embedded / indexed run by the worker (`kb_ingest`), retry per step, embed tickable by hand.
  Retrieval: BM25 always + local cosine when `LLM_EMBEDDINGS_URL` answers (RRF); **no embedding server here, so dev is
  lexical**, shown in the UI. Ask runs `answer_with_context` through the runner (run kind `ask`), effective class = max
  of caller, collection and every sent chunk's document; personal_sensitive stays local (test with a recording external
  transport: zero requests). Citations verified; nothing retrieved = unanswerable, no model call. Class ceiling: member
  client_confidential, manager+/service personal_sensitive.
- **Settings & consent** (`routers/settings.py`, `services/consent.py`): tenant settings moved from `gateway.py` (now
  also `consent_enforcement`, `playground_enabled`); per-tenant purpose register drives every run, vault write and
  reveal (`common.check_purpose(purpose, db, tenant)`); per-purpose retention; consents with warn/enforce; tenant setup
  checklist (6 items). Screen opens at manager (admin edits).
- Migration `0003`. Decisions D-K1..D-K8, D-C1..D-C5 in `spec/09-OPEN-QUESTIONS.md`.
- **Verified 2026-10-31**: `pytest -q` 92 passed; `alembic upgrade head` + `alembic check` clean (SQLite); `npm run build`
  ok; `npm test` 9 passed; `e2e/smoke.py` OK; Playwright pass over both screens as admin/manager/member/viewer at 1440
  and 375 (27 checks, no page errors; script kept outside the repo), screenshots `D:	mp\pracsi-test\pracai\planned\`.

## Not built
- pgvector / `tsvector` (vectors are JSON, BM25 in Python: fine for thousands of chunks, not NFR-06 scale); no
  embedding server installed; embedding batches not recorded as runs; pulling pracMDOCR Markdown by job reference;
  system collections are supported but none is seeded (Q-12).
- Legal holds, party data view/erase (CNS-06); consent evidence is a free-text reference.
- Party webhooks (INT-02), async result webhooks (INT-03), rate limits (SEC-03), 80% budget warning event, daily usage
  summary event.
- Task version editor and routing preference editor in the UI (APIs exist).

## Known gaps and risks
- No local model has been installed or benchmarked (no downloads by design); all runs so far used the fake model.
  `tools/check_local_model.py` reports reachability; install steps in `docs/setup.md`. Q-13 benchmark still open.
- The fake provider is ordered first (priority 0) when enabled; production must set `LLM_FAKE_ENABLED=false`.
- PostgreSQL not exercised in this session (tests and dev on SQLite); arrays are JSON columns, not `uuid[]`/`text[]`.
- No NER: names are redacted only when passed as `known_entities` (Q-06).
- Each tenant's purpose register is seeded with the union of the suite list and pracMDOCR's codes; a single shared list
  in SUITE-CONTRACTS is still open (Q-15).
- Dev DB keeps synthetic leftovers from the 2026-10-31 Playwright pass: inactive purposes `e2e_<time>` and consents for
  `Test Party <time>` (no delete API for either, by design).
- Budget exhaustion blocks external candidates; when nothing local is allowed the error is 409 `no_allowed_model`,
  not 429 `budget_exceeded`.
- Run detail shows the restored output only for async runs (encrypted on the run until retention); inline results are
  returned once and not kept.
- CPU-only: drafting is slow (minutes) and one request at a time (Q-01). Ports 8363/8364 proposed (Q-10).
- `pracai` is not yet registered in PracAuth (Q-09).
- gap1 P0-06 (2026-11-04): task `structured_json` (caller-supplied schema) serves PracFinance and PracSync; service keys `pracroc`, `pracfinance`,
  `pracsync` (scope `tasks`) must be issued at deploy. No OpenAI-compatible facade yet, so pracAgentLite cannot route through pracAI (its
  Q-04); no image input, so PracFinance picture extraction (PAM-056) is off through pracAI.

## 2026-11-05 endpoint trust hardening
GW-02/GW-04/GW-10: exact deployment-owned endpoint trust, environment proxies disabled, redirects rejected, and safe health checks. DNS integrity and host/container egress enforcement remain deployment requirements; AgentLite still connects directly to its configured model server.

## Repository diagnostic confidentiality (2026-11-06)
SEC-06: routing-test assertions retain only path/line/kind, with raw source lines removed before assertion introspection. Synthetic subprocess regression verifies confidentiality of failing output. Existing real-repository scanner findings remain violations; this change does not hide findings or modify scanner exclusions. Verification: 2 focused synthetic scanner tests passed (1 real-repository assertion deselected); actual repository assertion separately ran and retained its expected failure for pracROC/.runtime/backups/20261005-181916/original.env:1, finding kind model API key setting. Failure output contained only location/kind, without source or setting value. No full unrelated suite repeated for this tests/documentation-only change; prior full-suite baseline remains unchanged.


### 2026-11-06 client-original processing implementation (not deployment completion)

Person-bound original-value tasks, current assignment/session/app-grant checks,
local token resolution, encrypted inline/async results, terminal delegation cleanup,
current-scope run retrieval, sensitive summary/draft allowlists, actual Vault
extract-store, safe validation/audit diagnostics and typed local chat/tools are
implemented in pracAI. Knowledge reads now validate actual collection/all-document
scope; new KB text/metadata/chunks/terms/vectors are encrypted (migration 0004).
Legacy rows are deliberately not rewritten and still need controlled repair.

Focused synthetic tests cover full PAN, unassigned denial, token mismatch, service
impersonation, revocation/expiry, chat tool continuation, original KB search and
ciphertext storage. Full backend legacy-fixture updates and final check results are
tracked separately; do not infer a suite-wide DONE claim from source presence.
Existing root routing scanner still detects a model API key setting in an old
pracROC backup; no secret value is copied here and the failure is not suppressed.

AgentLite/MCP person-context forwarding and end-to-end office workflows remain
next phases. Actual facade smoke passed 1 test/eight checks/five real local-model
HTTP calls with finite synthetic person/client authority: exact raw/token PAN,
tool continuation, pre-inference denial, mid-inference revocation withholding and
private log omission. The pinned 0.6B model is plumbing evidence, not CA accuracy
or live deployed PracAuth/Vault end-to-end verification.
No production settings, services, client data, deployments or network rules changed.
Full Aadhaar workflow permission policy remains unspecified; VPN allowlisting
awaits actual CIDRs. Public prose detection is bounded, not universal DLP.

### 2026-11-08 KB authority review amendments

Queued client ingestion uses encrypted expiry-bound requesting-person delegation,
fresh identity/client checks and structural whole-collection scope checks before
document decryption, before/after each step and before completion. Revocation or
scope change rolls back new text/chunks/vectors. Terminal jobs clear delegation;
worker ingestion audit records the actual verified person. Unscoped jobs cannot
inherit client rights if later rebound. Retry metadata has a final access check.

Effective collection PATCH metadata/class and document metadata now require
client scope for detected confidential material. Public PDF text is classified
after local extraction and before publication/indexing; private detections clear
the parsed text and require a client collection. Legacy unbound detected-private
metadata/documents/chunks are withheld before repair. Provenance stores fixed
person/configured service app keys and verified actor IDs. No legacy data repair
was run. These guards remain bounded detectors, not universal DLP.

Frontend source is frozen after 25 tests across 4 files and production build PASS.
Fresh isolated SQLite/PostgreSQL upgrades through migration 0004 and Alembic
checks passed; neither modified production data. Backend final post-review full
suite: **173 passed, 14 retired Vault-route skips, 1 failed** in 310.36 seconds;
the sole failure is the unchanged root scanner backup finding. All new KB cases
passed. Source is frozen for the next app integration phase, not deployed.

- 2026-11-20: Account menu, My profile, Account settings and dark mode added (pracappsdesign v1.17). Names and e-mail are changed
  by an administrator in PracAuth; dark mode follows only the `--pr-*` tokens, so any raw colour left in this app's own CSS
  shows light in dark mode.

- 2026-11-20 (prod1 PR-01, E2E1 D-J10-01): `PRACAUTH_TENANT_ID` is required outside `APP_ENV=local|test`; the API refuses to start
  without it (unset `APP_ENV` counts as production). Still open: a removed PracAuth grant keeps working until the access token
  expires (PracAuth `ACCESS_TTL`, 10 minutes by default); a live re-check needs a scoped PracAuth introspection credential
  (PracAuth spec 09, prod1 PR-01), not the PracAuth admin key.
