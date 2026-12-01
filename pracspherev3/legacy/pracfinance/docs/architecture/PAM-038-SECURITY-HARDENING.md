# PAM-038 Security hardening

Status: **Done** 2026-10-11 (GAP-SEC-01 header-only authentication is **open and a release blocker**; no malware scanner and no real SSO exist here) · Part 13 · Requirements: PAM-SEC-01 to PAM-SEC-07, PAM-SEC-09, PAM-SEC-11, PAM-AUD-02, PAM-DEP-06, PAM-DOC-06, PAM-INT-02 · New decisions: O1 to O9 in [PAM-000-DECISIONS](PAM-000-DECISIONS.md) · No migration · Builds on [PAM-003](PAM-003-AUTH-AND-COMPANY-CONTEXT.md) (route guards), [PAM-006](PAM-006-DOCUMENT-STORAGE-AND-UPLOADS.md) (uploads, scanner), [PAM-018](PAM-018-INTEGRATION-ARCHITECTURE.md) (secret store) and [PAM-034](PAM-034-MATE-ACTIONS.md) (Mate guardrails)

## What was reviewed and what was found

| Area | Review | Finding | Result |
|---|---|---|---|
| Route guards | All 266 routes of `/automate`, `/connect`, `/bank` and `/tax`, from the OpenAPI schema, not from `app.routes` (which hides lazily included routers) | Every route has an explicit permission; every path-ID resource of `/automate` has a scope resolver; five write routes are guarded by a view permission, each for a reason (O8) | Test fails on a sixth (`TT-PAM-038-01a`) |
| Authentication | Every route without a subject; an unknown subject; a user holding nothing; a read-only user on every write | 401 / 401 / 403 / 403 everywhere; the Tally agent routes (`/api/agent/v1`, outside the header identity on purpose) give the same 401 for no credential and a wrong one | Tested (`TT-PAM-038-01c` to `01h`) |
| Tenancy | Real ids from company A1 offered to organisation B and to company A2 on every route that names a document or a voucher; a path id that names nothing for an authorised user | Always 404, never 2xx, never 500 | Tested (`01f`, `01g`) |
| Input validation | Wrong-shaped bodies, bad JSON, bad cursors and limits | 422 with the platform envelope and the fields named; nothing written | Tested (`TT-PAM-038-12`) |
| File security | The upload validator (type by content, size, executable, macro, archive, name) was reviewed; the two places that read **bytes directly** were not behind it | The GSTR-2B Excel import and the statement reader would have opened a small workbook that expands to gigabytes. Both now refuse it before any library opens it (O6). A Tally XML answer with a `DOCTYPE` or entity is refused whole | Fixed and tested (`TT-PAM-038-06a`, `-07`, `UT-PAM-038-05`) |
| Rate limiting | None existed (`RateLimitedError` was defined and used nowhere) | Built (O1, O3): upload, extraction, Mate and sync triggers answer 429 with `Retry-After` | Tested (`TT-PAM-038-02`) |
| Safe logging | Every `log.` call under `automate`, `platform` and `integrations`; the job runner logged an exception's whole message, which can quote the document | A redaction filter on `Logger.makeRecord` (O2); the runner logs the exception's kind only | Tested end to end (`TT-PAM-038-03`) |
| Credentials at rest | Connector secrets (PAM-018) and the AI key | Ciphertext in the database, never in a read route, a log, an audit row or the health report: a sentinel was searched for in every table (as text) and in the response of every GET route of `/automate` and `/connect` | Tested (`TT-PAM-038-11`) |
| Mate tool permissions | The tool catalogue and the imports of the Mate package | Every tool names a permission the person must hold; none needs `post`, `approve`, `sync` or settings; no write tool does more than prepare; Mate imports nothing that posts, approves or sends to Tally | Tested (`TT-PAM-038-05`, with `TT-PAM-033-03`, `TT-PAM-034-01/02`) |
| Production startup | The scan policy was a setting nobody enforced (C5) | The API refuses to start in production with `warn`, or `enforce` without a scanner that answers (O4) | Tested through the real lifespan (`TT-PAM-038-13`) |
| Dependency health | None | `GET /api/health/dependencies` (O7) | Tested (`TT-PAM-038-14`) |
| Dependencies | `pip-audit` and `pnpm audit` | See O5: nothing in the run-time closure; 2 recorded advisories in `pytest`; none in 230 Node packages | Recorded (`TT-PAM-038-04`); report in `apps/automate/tests/reports/dependency-audit.json` |
| SSRF | The Tally host a person types | Never link-local or a metadata name, and on the list when `PRACFINANCE_TALLY_ALLOWED_HOSTS` is set (O9) | Tested (`UT-PAM-038-07`) |

## What exists now
- `app/core/log_redaction.py`: the masks (GSTIN before PAN, because a GSTIN holds a PAN), the filter, the installer; used by the API's `configure_logging` and by the worker.
- `app/core/rate_limit.py`: the route table (`classify`), the sliding-window limiter (the clock is a parameter), the middleware, between the authorization middleware and the request-history middleware.
- `app/core/startup_checks.py`: `production_problems` (pure) and `verify_startup`, called from the application's lifespan.
- `app/core/dependency_health.py` and `GET /api/health/dependencies`.
- `scripts/dependency_audit.py`: runs both audits, classifies the findings, writes the report, exits 0 (pass), 1 (blocked) or 2 (could not run).
- The route-guard sweep and every other check in `backend/tests/pam/technical/test_pam038_security.py`; the pure logic in `backend/tests/pam/unit/test_pam038_security_logic.py`.

## What the first full run found in this batch's own work
- **The redaction filter broke the server's access log.** It replaced the arguments of every record by one flattened message, and uvicorn's access formatter unpacks five arguments, so each access line raised inside the logging module (1,620 "Logging error" blocks in one functional run, and two 15-second waits that then expired). No test noticed, because the request itself still succeeded. The filter now cleans the arguments of uvicorn's records one by one (`UT-PAM-038-01l`), and the functional runner fails any run whose server log has such a block.
- **A long traceback was replaced by its length**, like a pasted message, which would have left an operator nothing to debug with (found because a dead-letter test printed `[27257 characters of text removed from the log]`). Tracebacks are now masked and kept (`UT-PAM-038-01m`).
- **The job runner logged an exception's whole message**, which can quote the document being read. It now logs the kind of exception only; the message stays on the job row (decision O2).

## GAP-SEC-01 (header-only authentication): status, honestly
Unchanged and **open**. PracAutoMate reuses the `X-User-Subject` header; any caller who can reach the API can name any subject, so every guard above protects against a mistake or a lower-privileged user, not against someone who can forge the header. Until the platform delivers token verification: put the API behind an authentication layer that sets `X-User-Subject` itself and strips it from client requests, and do not expose the API directly. PAM adds no second authentication system (rule 4 of the context file). It is listed in the tracker (GAP-PAM-28), in spec/11 and in the release checklist.

## Tested
Unit: 61 pytest (`test_pam038_security_logic.py`): the masks and the filter (identifiers, accounts, e-mail, secrets, long messages, extra fields, tracebacks, idempotence, the installed hook), the route table and the sliding window, the production rules, the health report, the audit classification, the Tally parser and host rules. Technical (`test_pam038_security.py`): the sweep over all 266 routes, four buckets past their limit with the right `Retry-After`, the logging run, the dependency audit, the Mate sweep, the zip-bomb and hostile-upload cases, the secrets sweep over every table and every GET response, the 422 cases, the real lifespan refusing, the health report with its private values absent.

## Not verified, not built
- **No malware scanner** (GAP-PAM-27): the production refusal was proved with a scripted scanner and with the absence of one; `clamd` itself was untested. *(Superseded 2026-10-11 by [PAM-042](PAM-042-MALWARE-SCANNER.md): the refusal was re-tested against a real clamd, `TT-PAM-042-L5` and `-L6`.)*
- The rate limiter is per process (GAP-PAM-47) and its numbers are a guess (O1).
- A sentence from a document with no identifier in it cannot be recognised by any filter (GAP-PAM-48); the plan is that code never logs content, and the review above found none that does.
- No network-level egress rule for the Tally host; no penetration test; no review of the front end's handling of a 429 beyond showing the server's message.
