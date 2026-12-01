# PracAutoMate (`@pracfinance/automate`)

PracFinance › **PracAutoMate** turns source documents and bank data into reviewed, validated accounting
vouchers, exports them to TallyPrime, and reconciles bank, GST and Tally data. The assistant is **Mate**.
It is functionally inspired by Suvit; no code, branding, assets or UI is copied.

**Status (2026-10-14, after PAM-057):** PAM-001 to PAM-049 are built and tested, PAM-050 refreshed the release readiness, and PAM-051 (phase 3) walked every screen of the running application in a browser, fixed the ten small defects it found and kept the walk as a spec (`tests/e2e/pam-051-smoke.spec.ts`; [the audit](../../docs/architecture/PAM-051-FUNCTIONAL-AUDIT.md)). PAM-052 added the bridges: a verified purchase invoice or expense bill can become a draft Payables bill or expense claim, made by those modules' own services, instead of a voucher ([the ADR and narrative](../../docs/architecture/PAM-052-BRIDGES-TO-PAYABLES-AND-EXPENSES.md)). PAM-053 added the outward bridge (Billing's GSTR-1 data against PracAutoMate's sales vouchers and documents) and the GSTR-3B working paper, prepared for a person with every figure's source and never filed ([narrative](../../docs/architecture/PAM-053-GST-OUTWARD-BRIDGE-AND-GSTR-3B.md)). PAM-054 added tax deducted and collected at source: versioned rule data (a shipped draft that **nobody has reviewed**), the assessment of a voucher with its working, the payee's year, certificates, a TDS or TCS line that goes through the ordinary approval, and a quarterly working statement shaped like a 26Q or a 27EQ that is **not** a file for TRACES ([narrative](../../docs/architecture/PAM-054-TDS-AND-TCS.md)). PAM-055 added the purchase-side e-invoice checks: the QR code of a supplier's invoice is read and compared with the print, the IRN and e-way bill number are checked for their shape, an IRN seen twice in a company is a suspected duplicate, and an invoice from a supplier the company expects an IRN from that has none is flagged; **no signature has been verified against a key of the real system** (none is shipped or fetched) and no portal is called ([narrative](../../docs/architecture/PAM-055-PURCHASE-EINVOICE-CHECKS.md)). PAM-056 added review ergonomics: line items can be added, removed and restored in the review (kept as append-only corrections, the totals checked again at once, the voucher draft rebuilt or said to be out of date), fields are highlighted on pages the server draws (GAP-PAM-63), a PDF of several invoices can be split into documents that keep their parent link and hashes (the parent is never deleted or booked), and a scan can be sent to the model as pictures, which is **off by default** and **verified only for generated scans and OpenAI `gpt-4o`** ([narrative](../../docs/architecture/PAM-056-REVIEW-ERGONOMICS.md)). PAM-057 added the Tally two-way sync: a voucher that is reversed after it was sent to Tally gets a **proposed** reversing Journal that a second person approves (never a cancellation, never sent by itself), the schedule of a company (masters, a check for changes, an opt-in send of posted vouchers, the comparison) runs on the job worker started by hand, and a voucher or a mapped ledger that was altered or deleted in Tally is shown with both sides so that a person chooses which is right; **none of it has been run against TallyPrime** (the live cases are written and Blocked) ([narrative](../../docs/architecture/PAM-057-TALLY-TWO-WAY-SYNC.md)). The release is **not signed off and
not production-ready**. Since the first verdict (PAM-040) the build gained a live AI verification for one provider and model (PAM-041), a malware scanner verified on the development machine (PAM-042), real authentication for
PracAutoMate in `token` mode (PAM-043), encryption at rest and governed disposal (PAM-044), `.xls`, `.zip` and foreign-currency capture (PAM-045), GST completeness (PAM-046), e-mail, bucket and folder ingestion (PAM-047), dimensions
and settlement through Billing and Payables (PAM-048), and separate worker processes with a shared rate limiter (PAM-049). What still stands between this build and production is in the Blockers table of
[IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md) and in section 16 of [APP-18](../../spec/APP-18-AUTOMATE.md): the other sixteen apps still use the header identity (GAP-SEC-01), no scanner, https or `token` server exists on
a production host, no real GSTR-2B file has been imported, nobody has reviewed the GST rule pack, the Tally connector agent has not run over a real network, the live Tally suite has not been re-run on the final build
(TallyPrime on the development machine needs a restart by a person, GAP-PAM-62), and nobody has signed [RELEASE-CHECKLIST.md](tests/functional/RELEASE-CHECKLIST.md). `python scripts/release_gate.py` prints the verdict from those documents
and never says "ready" while any of that is open. Nothing in this app is shown as available that is not built, and nothing is called verified without a recorded live run.

## Where things are

| What | Where |
|---|---|
| Product contract (requirements, data model, lifecycles) | [spec/APP-18-AUTOMATE.md](../../spec/APP-18-AUTOMATE.md), annexes [18A Tally](../../spec/APP-18A-AUTOMATE-TALLY.md) and [18B GST](../../spec/APP-18B-AUTOMATE-GST.md) |
| Architecture decisions D1 to D12 and every autonomous decision after them | [docs/architecture/PAM-000-DECISIONS.md](../../docs/architecture/PAM-000-DECISIONS.md) |
| Per-batch narratives | `docs/architecture/PAM-0NN-*.md` |
| Operations: install, the malware scanner, encryption and disposal, workers and the rate limiter, ingestion channels, backup, troubleshooting | [PAM-INSTALL.md](../../docs/operations/PAM-INSTALL.md), [PAM-CLAMAV.md](../../docs/operations/PAM-CLAMAV.md), [PAM-ENCRYPTION-AND-DISPOSAL.md](../../docs/operations/PAM-ENCRYPTION-AND-DISPOSAL.md), [PAM-WORKERS.md](../../docs/operations/PAM-WORKERS.md), [PAM-INGESTION.md](../../docs/operations/PAM-INGESTION.md), [PAM-DOCUMENT-STORE-BACKUP.md](../../docs/operations/PAM-DOCUMENT-STORE-BACKUP.md), [PAM-TROUBLESHOOTING.md](../../docs/operations/PAM-TROUBLESHOOTING.md) |
| The release: verdict, owner's checklist, what only a person can close | [APP-18 section 16](../../spec/APP-18-AUTOMATE.md), [RELEASE-CHECKLIST.md](tests/functional/RELEASE-CHECKLIST.md), `python scripts/release_gate.py`, [PAM-050](../../docs/architecture/PAM-050-RELEASE-REFRESH.md) |
| How each external system is connected and what is verified | [PAM-INTEGRATION-GUIDE.md](../../docs/integrations/PAM-INTEGRATION-GUIDE.md) |
| Implementation prompts (the build plan) | [prompts/pracautomate/](../../prompts/pracautomate/) (`00-CONTEXT.md` first) |
| Product vision | [prompts/pracautomatic.md](../../prompts/pracautomatic.md) (where it conflicts with `00-CONTEXT.md`, `00-CONTEXT.md` wins) |
| Test plan, traceability, written functional cases | [tests/](tests/) |
| The running-app audit (every screen walked in a real browser, the defects found, what the walk cannot see) and the durable walk | [PAM-051-FUNCTIONAL-AUDIT](../../docs/architecture/PAM-051-FUNCTIONAL-AUDIT.md), [tests/e2e/pam-051-smoke.spec.ts](tests/e2e/pam-051-smoke.spec.ts), `python scripts/pam_walk_report.py` |
| Bridges to Payables and Expenses (a verified invoice as a draft bill or claim through those modules' own services, the ADR, the database guard, what is not done) | [PAM-052-BRIDGES-TO-PAYABLES-AND-EXPENSES](../../docs/architecture/PAM-052-BRIDGES-TO-PAYABLES-AND-EXPENSES.md) |
| GST outward bridge and GSTR-3B working paper (Billing's GSTR-1 data against PracAutoMate's, the paper's tables and statuses, versions, exports, what is never computed) | [PAM-053-GST-OUTWARD-BRIDGE-AND-GSTR-3B](../../docs/architecture/PAM-053-GST-OUTWARD-BRIDGE-AND-GSTR-3B.md) |
| TDS and TCS (the rule data and its review, the assessment, the TDS line on a voucher, certificates, the quarterly statement, what is unreviewed and not covered) | [PAM-054-TDS-AND-TCS](../../docs/architecture/PAM-054-TDS-AND-TCS.md), [APP-18C](../../spec/APP-18C-AUTOMATE-TDS.md) |
| Tally two-way sync (a proposed reversing Journal that another person approves, a schedule per company on the job worker, the register of changes found in Tally with both sides and the choice of which side wins; unverified against TallyPrime) | [PAM-057-TALLY-TWO-WAY-SYNC](../../docs/architecture/PAM-057-TALLY-TWO-WAY-SYNC.md), [APP-18A](../../spec/APP-18A-AUTOMATE-TALLY.md) |
| Review ergonomics (line items added and removed in the review, field highlights on pages the server draws, a PDF of several invoices split into documents with their lineage, picture input for scans that is off by default and verified only for what a live run covered) | [PAM-056-REVIEW-ERGONOMICS](../../docs/architecture/PAM-056-REVIEW-ERGONOMICS.md), [APP-18E](../../spec/APP-18E-AUTOMATE-REVIEW.md) |
| Purchase-side e-invoice and e-way bill checks (the QR code, the signature that is not verified, the IRN and its duplicates, the expectation per supplier, what is unverified and not covered) | [PAM-055-PURCHASE-EINVOICE-CHECKS](../../docs/architecture/PAM-055-PURCHASE-EINVOICE-CHECKS.md), [APP-18D](../../spec/APP-18D-AUTOMATE-EINVOICE.md) |
| Backend | `backend/app/modules/automate/` with the routers `backend/app/api/automate*.py` at `/api/v1/automate` |

## Modules

Documents, Extraction (reading and review), Smart bookkeeping, Vouchers and Exceptions, Tally Sync, Bank, Reconciliation, GST Intelligence,
Automation Studio, Review Center, Mate, Reports, Integrations, Settings (access, accounting, AI, documents, approvals, GST, retention, notifications, audit log) and the Overview.

## Install

An empty PostgreSQL database, then (details and the update path in [PAM-INSTALL.md](../../docs/operations/PAM-INSTALL.md)):

```text
cd backend
python -m scripts.pam_install migrate                  # every migration, in order
python -m scripts.pam_install bootstrap --org "Your Company" --entity MAIN --subject first.admin
uvicorn app.main:app --port 8050                       # the API
python -m app.workers.background_jobs                  # the job worker (one or more)
python ../scripts/run_pam_worker.py --concurrency 2    # or the PAM-049 worker: runners, per-type limits, graceful stop (docs/operations/PAM-WORKERS.md)
```

For development: `pnpm install` once from the repository root, `python scripts/run_backend.py --port 8050` (starts the
`pracfinance-pg` container on :5440), `pnpm dev:automate` (this app on http://localhost:5320, strict port, D11). `/api` is proxied to
`PRACFINANCE_API_URL` (default `http://localhost:8050`). Sign in with the user name (the subject in `security_users`) and the password an administrator set with
`python scripts/set_password.py --subject <name>` (PAM-043; the other apps still use the `X-User-Subject` header, GAP-SEC-01). There is no SSO, no second factor and no password reset. The app also appears as a card in Finance Home for users holding `automate.view`.

## Environment

Every setting is a `PRACFINANCE_*` environment variable (or a line in `backend/.env`); [backend/.env.example](../../backend/.env.example) lists all of them and gives no value to a secret.
The PracAutoMate ones:

| Variable | Default | Meaning |
|---|---|---|
| `PRACFINANCE_ENVIRONMENT` | `development` | `production` makes the API refuse to start with a scan policy other than `enforce`, or without a scanner that answers |
| `PRACFINANCE_AUTH_MODE` | `header` | `header` also trusts the legacy `X-User-Subject` header (the other apps still send it; development only); `token` accepts only bearer tokens and rejects the header. **Production refuses to start in `header` mode** |
| `PRACFINANCE_AUTH_SECRET` (secret) | unset | signs the access tokens, at least 32 random characters; production refuses to start without it; unset in development means a random secret per process (sessions end when it restarts) |
| `PRACFINANCE_AUTH_ACCESS_TTL_SECONDS`, `PRACFINANCE_AUTH_REFRESH_TTL_SECONDS`, `PRACFINANCE_AUTH_SESSION_MAX_SECONDS` | `900`, `28800`, `86400` | an access token lives 15 minutes; a refresh token unused for 8 hours expires; a sign-in ends 24 hours after it began |
| `PRACFINANCE_AUTH_LOCKOUT_THRESHOLD`, `PRACFINANCE_AUTH_LOCKOUT_SECONDS`, `PRACFINANCE_AUTH_LOGIN_IP_FAILURES_PER_MINUTE` | `5`, `900`, `30` | failed sign-ins before a user name locks, for how long (and the window failures count in), and failures per minute one address may make |
| `PRACFINANCE_AUTH_COOKIE_SECURE`, `PRACFINANCE_AUTH_PASSWORD_MIN_LENGTH` | unset (secure in production), `12` | the `Secure` flag of the refresh cookie, and the shortest password `scripts/set_password.py` accepts |
| `PRACFINANCE_DOCUMENT_DIR` | `var/pracfinance/documents` | where uploaded files are stored (content-addressed, immutable) |
| `PRACFINANCE_DOCUMENT_ENCRYPTION` | `auto` | `auto` seals every new file when a key is configured; `required` refuses to build the store without one; `off` writes plaintext. **Production refuses to start with `off` or without a key** ([PAM-ENCRYPTION-AND-DISPOSAL.md](../../docs/operations/PAM-ENCRYPTION-AND-DISPOSAL.md)) |
| `PRACFINANCE_DOCUMENT_ENCRYPTION_KEYS` (secret), `PRACFINANCE_DOCUMENT_ENCRYPTION_KEYS_FILE`, `PRACFINANCE_DOCUMENT_ENCRYPTION_PRIMARY` | unset | the master keys as `id:key` pairs (or a file of them, preferred), and the id that seals new files; make a key with `python -m app.platform.documents.maintenance genkey --id k1 --append-to FILE` (it is not printed) |
| `PRACFINANCE_SCAN_POLICY` | `warn` | `enforce` withholds every file that is not clean; production requires it |
| `PRACFINANCE_SCAN_CLAMD_HOST`, `PRACFINANCE_SCAN_CLAMD_PORT` | unset, `3310` | the ClamAV `clamd` that scans uploads. On the Windows development machine: `127.0.0.1` and `3311`, started by hand with `scripts/start_clamd.ps1` ([PAM-CLAMAV.md](../../docs/operations/PAM-CLAMAV.md)) |
| `PRACFINANCE_SCAN_CLAMD_TIMEOUT_SECONDS` | `30` | the whole of one scan (connect, stream, reply); a scan that takes longer counts as failed, and under `enforce` the upload is then refused |
| `PRACFINANCE_AI_PROVIDER` (`none` or `pracai`), `PRACFINANCE_PRACAI_URL`, `PRACFINANCE_PRACAI_SERVICE_KEY` (secret, scope `tasks`), `PRACFINANCE_PRACAI_TENANT`, `PRACFINANCE_AI_MODEL` (optional pracAI model hint) | `none` | the AI provider; none means deterministic extraction only. Never copy a key from another project |
| `PRACFINANCE_AI_TIMEOUT_SECONDS`, `PRACFINANCE_AI_MAX_RETRIES`, `PRACFINANCE_AI_LOG_PAYLOADS` | `30`, `1`, `false` | provider call limits; payload logging contains document text, leave it off |
| `PRACFINANCE_MATE_AI_PROVIDER`, `PRACFINANCE_MATE_AI_MODEL` | unset | Mate's own model; each unset value falls back to the matching `PRACFINANCE_AI_*` value |
| `PRACFINANCE_TESSERACT_CMD`, `PRACFINANCE_PDFTOPPM_CMD`, `PRACFINANCE_PDFTOTEXT_CMD`, `PRACFINANCE_OCR_TIMEOUT_SECONDS`, `PRACFINANCE_OCR_MAX_PAGES` | `tesseract`, `pdftoppm`, `pdftotext`, `120`, `10` | the OCR engine; Poppler draws the pages of the review (`pdftoppm`) and gives the words of a PDF with their boxes for the highlights (`pdftotext`, PAM-056) |
| `PRACFINANCE_TALLY_SYNC_ENABLED`, `PRACFINANCE_TALLY_SYNC_TICK_SECONDS` | `true`, `60` | the Tally schedule (PAM-057): `false` stops every scheduled run on this server (a run by hand still works); how often the ticker looks for a schedule that is due. The job worker runs the schedule and is started by hand |
| `PRACFINANCE_SECRET_STORE_KEY` (secret), `PRACFINANCE_SECRET_STORE_KEY_ID` | unset, `k1` | encrypts connection secrets; without a key none can be stored |
| `PRACFINANCE_TALLY_TIMEOUT_SECONDS`, `PRACFINANCE_TALLY_ALLOWED_HOSTS` | `20`, empty | Tally call limit; the hosts a direct Tally connection may name (set it in production) |
| `PRACFINANCE_RATE_LIMIT_ENABLED`, `PRACFINANCE_RATE_LIMIT_WINDOW_SECONDS`, `PRACFINANCE_RATE_LIMIT_UPLOAD`, `PRACFINANCE_RATE_LIMIT_EXTRACTION`, `PRACFINANCE_RATE_LIMIT_MATE`, `PRACFINANCE_RATE_LIMIT_SYNC` | `true`, `60`, `60`, `60`, `30`, `30` | requests per person and company per window on uploads, readings, Mate and Tally or connector calls (429 with `Retry-After` past it); shared by every API process since PAM-049 |
| `PRACFINANCE_RATE_LIMIT_STORE`, `PRACFINANCE_RATE_LIMIT_STORE_TIMEOUT_SECONDS` | `database`, `0.5` | where the counts live: `database` (the table `pam_rate_buckets`, migration 130, one allowance for all API processes; falls back to a per-process window while the table cannot be reached) or `memory` (one window per process); how long the table may take to answer before the fallback is used |
| `PRACFINANCE_JOB_TYPE_LIMITS` | `automate.extract_document=4,automate.tally.export=2` | how many jobs of a type run at once across all workers |
| `PRACFINANCE_INGEST_FOLDER_ROOT`, `PRACFINANCE_INGEST_ALLOW_PRIVATE_HOSTS`, `PRACFINANCE_INGEST_ALLOWED_HOSTS`, `PRACFINANCE_INGEST_CA_FILE` | empty, `false`, empty, empty | ingestion channels (PAM-047): the one directory the folder channel may use, whether a mailbox or bucket may sit on a private or loopback address, the host names a connection may name, and extra certificate authorities. A mailbox or bucket needs `PRACFINANCE_SECRET_STORE_KEY` to keep its password or keys |
| `PRACFINANCE_INGEST_ENABLED`, `PRACFINANCE_INGEST_TICK_SECONDS` | `true`, `20` | `false` stops every scheduled poll on this server; how often the worker looks for a connection that is due ([PAM-INGESTION.md](../../docs/operations/PAM-INGESTION.md)) |

Test-only variables (`PAM_TALLY_LIVE`, `PAM_TALLY_URL`, `PAM_TALLY_COMPANY`, `PAM_AI_LIVE`, `PAM_SCAN_LIVE`, `PAM_CLAMD_HOST`, `PAM_CLAMD_PORT`, `PAM_RUN_ID`, `PAM_TALLY_KEEP`, `PAM_TALLY_CLEAN_RUN`, `PAM_APP_PORT`, `PAM_E2E_*`) are never set on a server. Outside `PAM_AI_LIVE=1` the test runner and the PAM conftest neutralise `PRACFINANCE_AI_*` (the real key in `backend/.env` is for live cases only).

## Scripts

| Command | Does |
|---|---|
| `pnpm --filter @pracfinance/automate dev` | Vite dev server on 5320 |
| `pnpm --filter @pracfinance/automate build` | typecheck and production build |
| `pnpm --filter @pracfinance/automate typecheck` | `tsc -b` only |
| `pnpm --filter @pracfinance/automate test` | vitest unit tests (jsdom) |
| `pnpm --filter @pracfinance/automate e2e` | Playwright specs (needs the servers; use the runner below) |

## Tests

Run everything through the runner from the repository root (decision D12):

```text
python scripts/test_pam.py --tier unit|technical|functional|all|coverage [--batch PAM-0NN] [--regression]
                           [--tally-live] [--ai-live] [--scan-live] [--auth-mode header|token]
                           [--live-only] [--final-build] [--grep PATTERN] [--repeat N]
```

* **unit**: `backend/tests/pam/unit` plus vitest. No database, network or clock. 30 s budget for the tier.
* **technical**: `backend/tests/pam/technical`, in its own process against the throwaway database
  `pracfinance_pam_test` on the `pracfinance-pg` container (never the dev database; a hard guard enforces it).
* **functional**: Playwright specs in `tests/e2e` against the backend on `:8051` (test database) and the
  app on `:5320`, signed in as the seeded user `admin`. Written cases are in `tests/functional/`. `--final-build` builds
  the app first and runs the specs against `vite preview` of the build; the run also fails if the server log shows a logging error.
* **coverage**: unit and technical in one process under `coverage`; fails unless each of validation, posting, GST and the Tally builders is covered at 85 percent.
* **--regression** also runs the legacy backend suite against the recorded baseline of 57 known failures
  and the repository gates (`check_migrations.py`, `check_route_permissions.py`).
* Run the whole suite in **both** authentication modes (`--auth-mode header`, the default, and `--auth-mode token`, which is how production runs). `--scan-live` needs ClamAV started by hand (`scripts/start_clamd.ps1`).
  `--ai-live` needs a key in `backend/.env`; a whole-suite run does not use it (the specs assume no provider), so the live cases are selected by marker: `--tier technical --live-only --ai-live` (and `--live-only --scan-live`), then `--tier functional --grep FT-PAM-041-02 --ai-live` and `--grep FT-PAM-042 --scan-live`.
* Live Tally and AI tests are opt-in and skip, never mock, when the service is unavailable.
  Live Tally writes only to company `Test` and only `PAMTEST-<runid>-` objects, and cleans up.
* The dependency audit is `python scripts/dependency_audit.py` (also `TT-PAM-038-04`). The release gate is `python scripts/release_gate.py [--check] [--require-ready]` (PAM-050): it reads the sixteen criteria in APP-18 section 16.2, the owner's checklist and the gap registers, and says "NOT production-ready" until every criterion is plainly Met and a person has signed every checklist line.

Reports (JUnit XML, `summary.txt`, `summary.json`, the bulk-load timings, the query plans and the dependency audit) go to `tests/reports/` (gitignored).

## Operations

Backup and restore of the document store, the orphan sweeper and the install and update procedure are in
[PAM-DOCUMENT-STORE-BACKUP.md](../../docs/operations/PAM-DOCUMENT-STORE-BACKUP.md) and [PAM-INSTALL.md](../../docs/operations/PAM-INSTALL.md).
Stored files are encrypted by the application (PAM-044); the keys, their rotation, the migration of older files and the governed disposal of documents under the retention policy (Settings > Disposal, a daily sweep on the job runner) are in
[PAM-ENCRYPTION-AND-DISPOSAL.md](../../docs/operations/PAM-ENCRYPTION-AND-DISPOSAL.md).
File types (PAM-045): PDF, JPEG, PNG, CSV, XLSX and legacy XLS (read by `platform/documents/legacy_xls.py`, 10 MB cap, no macros), and a `.zip` that is unpacked into its files and never stored (`platform/documents/archive.py`; limits and refusals in the PAM-045 narrative). A voucher in a foreign currency is captured with its exchange rate and reviewed but **cannot be posted** (GAP-ACC-03).
Workers are separate processes you start yourself (`python scripts/run_pam_worker.py`; limits, graceful stop, the shared rate limiter and the metrics page are in [PAM-WORKERS.md](../../docs/operations/PAM-WORKERS.md)); nothing here installs a service or a scheduled task.
Documents can also arrive by e-mail (IMAP), from an S3-compatible bucket or from a folder (PAM-047): an administrator adds the connection on Integrations, a worker polls it, and each file goes through the same upload path, scan and extraction ([PAM-INGESTION.md](../../docs/operations/PAM-INGESTION.md); never used against a real provider, GAP-PAM-55).
With `PRACFINANCE_ENVIRONMENT=production` the API refuses to start unless the scan policy is `enforce` with a scanner that answers, the authentication mode is `token` with a secret, and a document encryption key is configured ([PAM-INSTALL.md](../../docs/operations/PAM-INSTALL.md)).
`GET /api/health/dependencies` reports the malware scanner, AI provider, OCR engine and Tally connector as available or unavailable. Logs carry no
document text, tax or personal identifier or secret (`app/core/log_redaction.py`). A dead-lettered job is retried from the Exceptions queue or `POST /api/v1/automate/jobs/{id}/retry`.

## Integrations

TallyPrime (direct or through the connector agent), AI providers, OCR, ClamAV, the ingestion channels (mailbox, bucket, folder), GSTR-2B files, bank statements and Pulse notifications:
what each does, how to connect it, how it is tested and whether it is verified are in [PAM-INTEGRATION-GUIDE.md](../../docs/integrations/PAM-INTEGRATION-GUIDE.md).

## Troubleshooting

[PAM-TROUBLESHOOTING.md](../../docs/operations/PAM-TROUBLESHOOTING.md): the API will not start (scanner, authentication, encryption key), sign-in and 401, 429 and 403 answers, documents that stay queued, workers that stop,
OCR and AI that are unavailable, the scanner that does not answer, a mailbox, bucket or folder that does not poll, a sealed file that cannot be opened, dead-lettered jobs, Tally that is unreachable or has not loaded the company, logging errors, a missing document file.

## Release readiness

Section 16 of [APP-18](../../spec/APP-18-AUTOMATE.md) walks the sixteen acceptance criteria one by one with the evidence and the limit of each. [RELEASE-CHECKLIST.md](tests/functional/RELEASE-CHECKLIST.md) is what a person has to see and sign.
Five things cannot be done by an agent and are never reported closed on its word: a real GSTR-2B file, a named GST reviewer, the connector agent over a real network, a person's look at the Tally Day Book, and the signature.
The narrative of the last refresh is [PAM-050](../../docs/architecture/PAM-050-RELEASE-REFRESH.md).

## Conventions

Money is a decimal string end to end (`src/lib/money.ts`; BigInt minor units, `en-IN` formatting only at
the display edge). UI primitives live in `src/components/ui` (not in `packages/ui`). See [CLAUDE.md](CLAUDE.md)
for the working rules.
