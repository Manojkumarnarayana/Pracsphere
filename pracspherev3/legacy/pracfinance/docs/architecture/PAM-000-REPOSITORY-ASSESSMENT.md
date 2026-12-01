# PAM-000 Repository Assessment

Status: Part 01 output · Date: 2026-10-10 · Author: unattended PAM-000 run · Basis: the working tree at commit `18df360b` on `main`, plus read-only inspection of `PracSync`, `pracAuto`, the local toolchain and the live TallyPrime server. Nothing in this document was copied from memory of an earlier session; each fact below was observed in this run, and the command or file that proved it is named.

Companion document: [PAM-000-DECISIONS.md](PAM-000-DECISIONS.md) (decisions D1 to D12 and the list of decisions taken autonomously).

## 1. Method and what was run

| Check | Result |
|---|---|
| Read `00-CONTEXT.md`, `01-discovery-and-decisions.md`, the original vision (`prompts/pracautomatic.md`, restored from git history, see §9) | Done |
| Read `README.md`, `spec/00`, `02`, `04`, `05`, `07`, `10`, `11`, `APP-16`, and the PAM part prompts 02 to 09 for what they expect from the decisions | Done |
| Read the backend: `main.py`, `core/*`, `db/*`, `accounting/*`, `modules/{security,connect,bank,tax}`, billing GST code, payables/billing posting paths, workers, last five migrations | Done |
| Applied all 94 migrations to an empty throwaway database on `pracfinance-pg` (:5440) | 94 of 94 applied, 183 tables (same as the dev DB), 4.5 s, database dropped afterwards |
| Applied each of the 94 migrations a second time (fresh connection per file) | 6 of 94 re-ran cleanly, 88 failed (for example `001` fails with `DuplicateTableError`). Legacy migrations are **not** idempotent |
| Baseline regression: `pytest` over the existing `backend/tests` before any change | **403 passed, 57 failed**, all 57 pre-existing (§7) |
| `scripts/check_migrations.py`, `scripts/check_route_permissions.py` | Both pass |
| Live read-only probe of TallyPrime on `localhost:9000` and its licence server on `localhost:9999` | §5 |
| New tests for this part | `UT-PAM-000-01..06` (6 passed) and `TT-PAM-000-01..03` (live, 3 passed; skip paths proven) |

## 2. Verification of every fact in `00-CONTEXT.md`

| 00-CONTEXT statement | Verdict | What was found |
|---|---|---|
| pnpm workspace `apps/*`, `packages/*`; 17 apps | Confirmed | `assets bank billing cash close connect cost expenses finance-home flow group inventory ledger payables plan pulse tax` |
| Packages `ui navigation api-client contracts finance-utils` | Confirmed, and all five are empty (`src/.gitkeep` only) | GAP-FE-01 still open. `packages/navigation` holds no app registry |
| React 19 + Vite 6 + TypeScript frontends, "mostly a single `App.tsx` + `api.ts` + `types.ts`" | **Corrected** | React `^19`, Vite `^6` (6.4.3 installed), TypeScript `~5.8`. 15 of 17 apps are small shells (11 to 171 lines of `App.tsx`; `ledger` is 80 dense lines). **`billing` is a real app**: 76 files, `lib/{api,context,hooks,router,format}`, `components/{ui,DataTable,pickers,...}`, `pages/*`. `pulse` has 13 files, `finance-home` one 532-line `App.tsx` |
| "No app uses TanStack Query, React Hook Form, Zod or a router" | **Corrected (nuance)** | No app depends on any of those libraries (no `vitest`, `@playwright/test`, `antd`, or router either). `billing` ships a hand-written hash router (`src/lib/router.tsx`: `useLocation`, `match`, `Link`) and its own context/hooks. So routing exists, home-grown |
| Vite proxies `/api` to `PRACFINANCE_API_URL ?? http://localhost:8050` | Confirmed | Every `vite.config.ts` has exactly that proxy. `apps/billing/README.md` still says :8000 (stale) |
| "apps on 5300+" | **Corrected** | **No app pins a dev port** (no `server.port` anywhere). `finance-home` is run with `--port 5300` by convention only. Ports 5173 to 5176 and 8000 are used by other projects on this box |
| One shared FastAPI service `backend/app`, SQLAlchemy async + asyncpg | Confirmed | FastAPI 0.142.2, SQLAlchemy 2.1.3, asyncpg 0.31.0, Python 3.13.12 (`requires-python >=3.11`) |
| Routers in `api/*.py`, domain code in `modules/<name>/{models,schemas,service}.py`, engine in `accounting/` | Confirmed | 23 routers registered in `main.py`. Billing and Pulse split their services into many files |
| Empty stubs: `platform/{documents,approvals,audit,access}`, `accounting/posting`, `integrations/{tally,banking,file_imports,sync_jobs}` | **Confirmed, and the list is longer** | Also empty: `platform/{identity,organisations}`, `accounting/{accounts,balances,dimensions,journals,periods}`, `integrations/{mappings,marketplaces,payment_gateways}`, `modules/ledger`. All are 0-byte `__init__.py` |
| (implied) approvals and audit are only stubs | **Corrected** | Real implementations live in `modules/security`: `approval_policies`, `approval_requests`, `audit_events`, `request_history`, plus `write_audit_event()`. The `platform/approvals` and `platform/audit` stubs are empty placeholders. PAM must build on these tables, not create parallel ones (D2) |
| Migrations are numbered raw SQL, latest `094_...`, no Alembic | Confirmed | `001` to `094`, contiguous, 94 files. No `schema_migrations` table in the dev DB (GAP-OPS-01) |
| "Postgres identifiers ≤ 63 chars... make DDL idempotent" | Confirmed as a rule, **corrected as to enforcement** | `scripts/check_migrations.py` checks only the file-name pattern `^\d{3}_[a-z0-9_]+\.sql$`, `BEGIN;` first, `COMMIT;` last, contiguity and uniqueness. It does **not** check identifier length (spec/02 §4 says it does). Pulse tables carry hash suffixes (`..._f0c1bf`) for that reason. Legacy files are not re-runnable |
| Auth: header-based `X-User-Subject` (+ org/entity headers), `core/auth.py`, `core/authorization_enforcement.py` | Confirmed, with detail that matters | Authorization is a **path-based ASGI middleware** (`AuthorizationAuditMiddleware`), not per-route `Depends`. `/api/v1/<module>/...` maps through `MODULE_PERMISSIONS`; an unmapped module becomes `__deny_unmapped_module__` (403). Entity and organisation scope resolution for path IDs is a hand-written `if module == ...` chain. A new `/api/v1/automate` router needs a `MODULE_PERMISSIONS` entry and resolvers or every request is denied |
| GAP-SEC-01 header-only auth | Confirmed open | `core/auth.py:get_actor` trusts `X-User-Subject`. No token verification anywhere |
| Specs `spec/00..11` + `APP-01..17` with Built/Partial/Planned labels | Confirmed | Plus `APP-14A`. **`spec/11` is stale**: it states basis "migrations 001-086" (now 094) and still lists as open several Pulse items (GAP-PUL-01, 03, 04, 05, 08) that Batches 116 to 134 appear to have addressed; that was not re-verified here because PracAutoMate does not depend on them. §6 re-checks every gap PAM depends on |
| Tests: pytest in `backend/tests`, 46 files, mostly no DB | Confirmed, with detail | 46 files. Exactly **one** file touches Postgres: `test_billing_api_integration.py`, which runs against the **dev database** (via `PRACFINANCE_DATABASE_URL`) and creates its own org/entity/user. No `conftest.py`, no pytest markers, no frontend test runner |
| Local run: backend :8050 with `scripts/run_backend.py` auto-starting `pracfinance-pg` on :5440, seeded user `admin` | Confirmed | Backend answered `GET /api/health` on :8050; container `pracfinance-pg` (Postgres 16.15) up on 5440; role `pracfinance` is `SUPERUSER` and `CREATEDB`, which the throwaway test DB needs |
| `PracSync` (TallyPrime XML/HTTP client, own store of synced data) | Confirmed, with major caveats | §4 |
| `pracAuto` browser extension, never bypasses CAPTCHA/OTP/DSC | Confirmed | WXT + React; talks to the **PracSphere** backend, not PracFinance. No PracFinance integration exists |
| Live Tally `http://localhost:9000`, company `Test`, GUID `93e4896b-...`, books from 2026-04-01, empty | Confirmed | §5 |
| `bank` has reconciliation, GAP-BNK-01 says it never reaches `reconciled` | Confirmed | Nothing in `modules/bank` sets `BankTransactionStatus.RECONCILED`; `create_reconciliation` takes `statement_balance` and `ledger_balance` from the request body |
| Existing modules `tax`, `ledger`/`accounting`, `expenses`, `payables`, `connect`, `pulse` | Confirmed; `ledger` is not a module | There is no `modules/ledger` content; the ledger is `accounting/` |

## 3. What exists, what is a stub

### 3.1 Backend

| Area | State | Notes |
|---|---|---|
| Posting engine | **Built, minimal** | `accounting/service.py:post_journal(session, JournalCreate, idempotency_key, *, allow_soft_locked=False)`: entity-in-organisation check, period row locked `FOR UPDATE`, open/soft/hard rules, accounts active and in the entity, idempotency lookup by `(organisation, entity, key)`, source uniqueness by `(entity, source_type, source_id)`. **Commits inside the call** (GAP-ACC-07). No payload fingerprint (GAP-ACC-01), no numbering (GAP-ACC-09), no FX |
| Reversal | **Not built** as a shared service | `Journal.reversal_of_id` and `JournalStatus.REVERSED` exist but nothing writes them. `billing/invoicing_service.py:reverse_journal` is a private helper that posts a mirrored journal and sets neither field (GAP-ACC-11) |
| Callers of `post_journal` | 15 call sites | 14 in module services (assets 4, payables 3, cash 2, expenses 2, billing 1, close 1, inventory 1) plus `POST /api/v1/accounting/journals`. All inline in module services, all depend on the default auto-commit |
| Approvals | **Partial** | `security.ApprovalPolicy`/`ApprovalRequest` + `decide_approval` (segregation of duties, required permission). The requester and decider IDs come from the **request body** (GAP-SEC-03). No domain calls it; only Finance Home reads pending requests (GAP-IAM-01). No steps, thresholds or expiry |
| Audit | **Partial** | `audit_events` is written by the middleware for non-GET requests in a **separate session with errors swallowed** (GAP-AUD-01). `write_audit_event()` exists but is unused outside its own module and commits itself |
| Documents / uploads | **Not built** | No `documents` table. Billing stores attachments as `bytea` (10 MiB cap) via **base64 JSON**. `python-multipart` is **not installed**, so FastAPI cannot accept `multipart/form-data` today. Pulse writes artifacts to `PRACFINANCE_EXPORT_DIR` (`var/pracfinance/exports`) |
| Connect | **Partial** | `connector_profiles`, `mapping_profiles`, `import_jobs`, `staging_rows`, `sync_logs`; `ConnectorType.TALLY` exists. Stage, fingerprint, review and "complete" work; "complete" creates nothing (GAP-INT-01). `ConnectorProfileRead` returns `config_json` (GAP-INT-02). Webhook has no signature (GAP-INT-03) |
| Bank | **Partial** | JSON-row statement import with SHA-256 fingerprints at statement and line level (idempotent), bank-charge detection by keyword, `review`, `match` (a pointer only, GAP-BNK-02), user-typed reconciliation (GAP-BNK-01) |
| Tax | **Thin** | Versioned, effective-dated `tax_codes` (rate, control account, `effective_from/to`, `version`) and `tax_workpapers`. No GST computation in `tax` |
| GST code | **Exists, but in `billing`** | `modules/billing/gst.py`: state-code table, GSTIN regex (15 chars, `Z` in position 14) and state-code check, PAN check, `line_tax`, `document_totals`, `gstr1_section`, e-way validity. `compliance_service.py` builds GSTR-1 and e-way registers. **GSTIN has no check-digit validation.** `suppliers` has no GSTIN column, so there is no purchase-side GST data to match against GSTR-2B |
| Numbering | Billing only | `billing_sequences` per entity/document type/year. No journal numbering |
| Workers | One pattern | `workers/notification_scheduler.py`: PostgreSQL session advisory lock (`pg_try_advisory_lock`), interval loop, entry point `pracfinance-notification-governance-worker`. No generic job table |
| Config | `PRACFINANCE_` prefix | `core/config.py` has no AI, OCR, storage or Tally settings |
| Dependencies not installed | | `python-multipart`, `cryptography`, `hypothesis`, any OCR/AI SDK, `playwright` (Python). `Pillow` 12.3.0 is present only transitively (via reportlab) |
| Dependencies available | | `pypdf` 6.20.0, `reportlab` 4.5.1, `openpyxl` 3.1.5, `httpx` 0.28.1, `pytest` 8.4.2, `pytest-asyncio` 0.26.0 |

### 3.2 Frontend

| Item | Finding |
|---|---|
| Representative apps | `ledger` is a compact, minified-style `App.tsx` that handles money as JS `Number` (not to be copied). `billing` is the model to follow: typed `lib/api.ts`, context, hooks, router, `components/ui.tsx`, page folders |
| Sign-in convention | A typed subject stored in `localStorage` (`pracfinance.userSubject`, `pracfinance.organisationId`, `pracfinance.legalEntityId`, `pracfinance.periodId`); headers `X-User-Subject`, `X-Organisation-Id`, `X-Legal-Entity-Id` on every call; error envelope `{error:{code,message,details,request_id}}` |
| Suite launcher | `apps/finance-home/src/app/App.tsx` has a hard-coded `modules` array and `suiteBase` (`VITE_SUITE_BASE_URL`), with links like `${suiteBase}/<slug>/`. The backend half is the `module_permissions` dict in `api/finance_home.py` that decides `available_modules` |
| Test tooling | None in any app. `vitest` 5.0.2 (peer `vite ^6.4 || ^7 || ^8`, Node `^22.12 || ^24`) is compatible with Vite 6.4.3 and Node 24.12. Playwright browsers are installed under `%LOCALAPPDATA%\ms-playwright`: `chromium-1200`, `1228`, `1234`. `@playwright/test` 1.61.0 needs `chromium-1228` (present); 1.63.0 needs `1243` (absent) |

### 3.3 Local toolchain facts relevant to later parts

| Tool | Present? | Detail |
|---|---|---|
| Tesseract | Yes | v5.5.0, languages `eng`, `osd` **only** (no Hindi or other scripts), at `C:\Program Files\Tesseract-OCR` (on `PATH`) |
| Poppler (`pdftoppm`) | Yes | 25.07, via WinGet, on `PATH` |
| ClamAV | **No** | No `clamscan`/`clamd`. The malware-scan adapter cannot be verified live here |
| Docker | Yes | `pracfinance-pg` (Postgres 16.15) on 5440; many unrelated containers also run |
| Node / pnpm | Yes | Node 24.12.0, pnpm 10.28.1 |
| AI / OCR provider key | **No** | No provider configured in PracFinance. Per rule 4 of 00-CONTEXT no key may be borrowed from `pracROC/.env` |
| TallyPrime | Yes | §5 |

## 4. PracSync: what it is and why it is not a runtime dependency

`D:\pracspherev3\PracSync` is a full finance back-office suite built around Tally, not a thin Tally client. Facts from its own `PROJECT_CONTEXT.md` (dated 2026-08-21) and from the code:

- FastAPI + React 18 + Ant Design, ~274 frontend routes, 72 backend routers, 29 to 33 Alembic migrations, its own PostgreSQL database (`pracsync`), its own **JWT/bcrypt login and organisation/company model** (`auth.users`, `auth.finance_memberships`).
- **Database-first Tally gateway** (uncommitted at the time of its own snapshot): pages read only from `tally.synced_records`; a background loop pulls from Tally every 5 minutes; writes wait in an **approval outbox** (`tally.outbox`) for a human to approve inside PracSync. This is the "local database" the project instructions refer to.
- The Tally layer is a clean, separable package: `app/tally/{client,xml_builder,xml_parser,collections,constants,request_log}.py`, `requests/*` (one XML builder per master or voucher type) and `parsers/*`.
- Its own snapshot says the frontend build was failing (13 TypeScript errors), the backend suite had 3 failures, and the README is stale. Its backend was **not running** during this assessment (`:18743` did not answer).
- Reusable knowledge worth keeping (also encoded in the PAM-000 fixtures and tests):
  - Always declare a **fresh** collection name (`PracSync Ledgers`, ...) with `ISINITIALIZE="Yes"`. Re-declaring a built-in collection's `TYPE` can crash TallyPrime (`c0000005`).
  - Voucher `<DATE>` is `YYYYMMDD`; `SVFROMDATE`/`SVTODATE` use `DD-Mon-YYYY`.
  - Sign convention: debit leg `ISDEEMEDPOSITIVE=Yes` with a **negative** amount, credit leg `No` with a **positive** amount.
  - Tally emits illegal XML character references (`&#4;`). PracSync strips them in `xml_parser.py`. A plain `ElementTree.fromstring` crashes (reproduced here and locked in by `UT-PAM-000-04`).
- Things **not** to reuse: the module-level `tally_client` singleton bound to PracSync `settings`, the request log, and the parsers' use of Python `float` for money (PracAutoMate requires `Decimal`).
- Its inline XML test samples are minimal hand-written strings in `tests/*.py`; there is no fixture directory to copy. The PAM-000 fixtures recorded from the live server are richer and authoritative for `Test`.

## 5. Live TallyPrime probe (read-only, 2026-10-10)

All requests were `EXPORT` requests using fresh collection names (`PAM Companies`, `PAM Groups`, `PAM Ledgers`) and an explicit `SVCURRENTCOMPANY`. Nothing was written. The raw responses are saved as fixtures in `backend/tests/pam/fixtures/tally/`.

| Item | Observation |
|---|---|
| `GET http://localhost:9000` | `<RESPONSE>TallyPrime Server is Running</RESPONSE>` (HTTP 200). This is the XML gateway banner |
| `GET http://localhost:9999` | A different service: Tally's **licence server** (`License server is Running`). Reports Gateway Version 11.0, **Gateway Release 7.1.0 (29327)**, product TallyPrime, state "Paid Rental License". The serial number is deliberately not recorded here or in any fixture. Probes must not treat 9999 as the XML endpoint (`TT-PAM-000-01..03` skip with a precise reason if pointed at it) |
| Executable | `C:\Program Files\TallyPrime\tally.exe`, file version `1.1.7.1`, product `TallyPrime` |
| Companies loaded | Exactly one: `Test` (`NAME="Test"`), GUID `93e4896b-491d-40b6-979e-fd73abce32f6`, `STARTINGFROM` 2026-04-01, `BOOKSFROM` 2026-04-01, `ENDINGAT` 2026-04-01 (this is the last-data date, not the FY end) |
| Groups in `Test` | 28 default groups (15 primary with parent `&#4; Primary`, 13 sub-groups), each with GUID `<companyGuid>-<masterIdHex>`, `ALTERID`, `MASTERID` |
| Ledgers in `Test` | Exactly 2: `Cash` (under `Cash-in-Hand`) and `Profit & Loss A/c` (reserved name), opening balance 0.00 |
| Version via XML | A custom `Report` reading `$$SysInfo:...` returned an empty `<ENVELOPE>` for every expression, including a constant, so the version could not be read over the XML gateway in this run. The licence server banner is the reliable source for diagnostics. **Unverified**: the exact mapping of file version `1.1.7.1` to "Release 7.1.0" |
| Voucher export / import | **Not exercised.** Part 07 owns the first write. The company is still empty |

## 6. Existing gaps that PracAutoMate depends on (re-verified against code)

Severity and IDs are from `spec/11`. "Still open" means confirmed in the code on 2026-10-10.

| Gap | Open? | Evidence | Effect on PracAutoMate and handling |
|---|---|---|---|
| GAP-SEC-01 header-only auth | Open | `core/auth.py` | Release-blocking for any live use. PAM reuses the header model and records the blocker (D11, tracker) |
| GAP-SEC-03 approver/requester from body | Open | `security/service.py:create_approval_request`, `decide_approval` take user IDs from the payload | PAM approvals must take the actor from `get_actor` (D2, D4). Fixing the security router itself is out of scope |
| GAP-IAM-01 approvals not wired to domains | Open | Only `finance_home.py` reads `ApprovalRequest` | PAM is the first domain to wire it, through `platform/approvals` (D2) |
| GAP-AUD-01 / GAP-AUD-02 audit not transactional / not tamper-evident | Open | Middleware audit in a separate swallowed session; no hash chain | PAM writes domain audit **in the same transaction** via a new `platform/audit` writer; the hash chain stays an open gap |
| GAP-ACC-01 idempotency replay has no fingerprint | Open | `post_journal` returns the existing journal for the same key regardless of payload | PAM stores its own request fingerprint per posting key (D4) |
| GAP-ACC-07 posting commits separately from the document | Open | `post_journal` calls `session.commit()` | D4 adds a backwards-compatible `commit` switch used only by PAM |
| GAP-ACC-09 no journal numbering | Open | No series for journals | PAM allocates its own voucher numbers; journal numbering stays open |
| GAP-ACC-11 no reversal | Open | No writer of `reversal_of_id` | D4 adds the shared `accounting/posting` reversal PAM needs |
| GAP-ACC-02 no control-account flag | Open | `accounts` has no such column | PAM adds a guard against mixing direct vouchers with Payables/Billing control accounts (D4) |
| GAP-INT-01 / 02 / 03 connect apply, secrets, signature | Open | See §3.1 | Part 07 PAM-018 builds the secret store; apply is PAM's own path (D10) |
| GAP-BNK-01 / 02 reconciliation and matching | Open | No code sets `RECONCILED` | PAM-025 fixes it in `bank` by the smallest compatible change (D10) |
| GAP-TAX-01 no GST on `tax` | Partly closed elsewhere | GST outward logic exists in `billing`; the purchase side has none and `suppliers` has no GSTIN | D9: rule data and GSTIN check-digit in `tax`; supplier GSTIN is a prerequisite recorded for Part 09 |
| GAP-EXP-01 no file storage | Open | base64/bytea only | D8 fills `platform/documents` |
| GAP-OPS-01 no migration runner | Open | Looping `psql -f`; legacy files not re-runnable | D3/D12: PAM migrations are idempotent; the test fixture applies all files with `asyncpg` |
| GAP-TST-01 no DB-backed tests | Open (one dev-DB file) | §1 | D12 builds the throwaway-DB harness |
| GAP-FE-01 empty shared packages | Open | `.gitkeep` only | D1: PAM keeps its own primitives; promotion to `packages/ui` is later |
| GAP-API-01 / 02 free-text 409s, no cursor pagination | Open | `core/errors.py` maps `HTTPException` to code `http_error` | PAM defines typed error codes and cursor pagination for its own routes |

## 7. Baseline of the existing test suite (regression reference)

`pytest` over `backend/tests` before any PAM change: **403 passed, 57 failed** in 15 s. The failing set is recorded in `backend/tests/pam/fixtures/baseline_legacy_failures_2026-10-10.txt`.

- 53 failures in `tests/test_authorization_enforcement.py`: tests written before Batch 113 (explicit Pulse governance RBAC) still expect `pulse.view`; the middleware now returns `pulse.governance.view`.
- 3 failures in `tests/test_pulse.py`: Pydantic contract errors.
- 1 failure in `tests/test_pulse_trial_balance.py`: `KeyError: 'equity'`.

None involve PracAutoMate, and none were touched. **Regression rule for all PAM batches:** the legacy suite may fail only on tests in the baseline file, and the pass count must not drop below 403. A newly failing legacy test is a PAM defect until proven otherwise.

## 8. Reuse map for vision modules A to O

| Module | Reuse | Missing, to be built by PAM |
|---|---|---|
| A Overview | `finance_home` context/summary/approval queue patterns; `pulse` dashboards | PAM metrics endpoint over PAM tables |
| B Documents | `reportlab`/`openpyxl`/`pypdf` for fixtures; Pulse export-dir pattern | `platform/documents` (table, storage, hashing, MIME sniffing, scan adapter, preview), multipart upload (`python-multipart`) |
| C AI extraction | `pypdf` text layer; Tesseract 5.5 + Poppler on this box | Provider-independent adapter, rule extractor, OCR adapter, correction capture, cost logging |
| D Smart bookkeeping | `bank` category/charge detection, `tax_codes`, accounts | Classification, ledger mapping, evidence |
| E Voucher engine | `accounting.post_journal`, period locks | Voucher drafts, state machine, validation, reversal (D4) |
| F Tally | PracSync XML knowledge, fixtures from §5, `connect` (`TALLY` type) | Transport, discovery, masters/voucher sync, agent contract |
| G Bank automation | `bank` module (import, fingerprints, match pointer) | Column profiles, XLSX/CSV/PDF ingestion, classification, ledger-computed reconciliation |
| H GST intelligence | `billing/gst.py`, `tax_codes`, GSTR-1 build | GSTIN check-digit, rate/rule data, HSN data, GSTR-2B import and match, ITC review |
| I Reconciliation | `bank_reconciliations`, Close bank control | One workbench with decision history across five reconciliation types |
| J Automation studio | Notification scheduler pattern, `recurring_forecast_rules` | Rules, executions, scheduler on the job runner |
| K Review and approvals | `security.approval_*`, Finance Home queue | Policy evaluation with thresholds, steps, delegation |
| L Mate | Nothing | Tenant-scoped, read-only assistant on the provider adapter |
| M Reports | `pulse` renderer (PDF/XLSX), snapshots | PAM processing reports |
| N Integrations | `connect` | Secret store, connection tests, agent registry |
| O Settings | `setup`, `billing_settings`, `security` | PAM settings, AI policy, retention |

## 9. Discrepancies in the prompt set itself (corrected in this run)

1. **`prompts/pracautomatic.md` does not exist in the repository.** It was created in commit `d8272c49` and deleted by `18df360b`, yet `00-CONTEXT.md`, `README.md` and parts 02 to 13 all tell the reader to open it. It is restored from `d8272c49` (byte-identical) so later parts can follow their own instructions. Delete it if the removal was intentional and repoint the parts.
2. `03-foundation.md` says to "use the `packages/ui` components"; the package is empty (§3.2). D1 resolves this: PAM-local primitives.
3. `03-foundation.md` PAM-004 asks for "a second run is a no-op" across all migrations; that is false for the 94 legacy files (§1). D12 scopes the assertion to PAM migrations.
4. `00-CONTEXT.md` contains the corrections in §2; they are applied in place and listed under "Verified corrections" in that file.
5. The working tree carries an uncommitted edit to `prompts/pracautomate/README.md` and an untracked `.claude/workflows/pracautomate.js` that belong to someone else's work. They are not part of any PAM-000 commit.

## 10. Evidence for the tracker (to be transferred by Part 02)

- PAM-000 / Part 01 tests: `UT-PAM-000-01..06` 6/6 passed; `TT-PAM-000-01..03` 3/3 passed with `PAM_TALLY_LIVE=1`; the same three skip with explicit reasons without the opt-in, when the port is closed, when another service answers (:9999), and when the company is not loaded (all four paths exercised).
- Live Tally run: 2026-10-10, read-only, company `Test`, 3 passed, 0 written. This is a **connectivity and discovery** pass only. The Tally integration remains **unverified** for masters sync and voucher export until Part 07's live suite passes.
- Full legacy regression after the PAM-000 files were added: see the final report in PAM-000-DECISIONS.md §"Verification record".
