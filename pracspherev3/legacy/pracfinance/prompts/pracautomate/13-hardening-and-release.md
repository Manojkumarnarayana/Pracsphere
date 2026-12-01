# PracAutoMate Part 13: Hardening and Release Readiness (PAM-038 → PAM-040)

Read `prompts/pracautomate/00-CONTEXT.md`, APP-18, `spec/08`, `spec/09`, `spec/10`, spec/11 and the tracker.
**Precondition:** Parts 03–12 are done or explicitly Blocked with a recorded reason.
Acceptance criteria: pracautomatic.md §16.

## Batches
- **PAM-038 Security hardening:** a review of every `/automate` route for tenant, company and
  permission guards (write an automated route-guard test that fails on any unguarded route), input
  validation, file-security checks, rate limiting on upload, extraction and Mate endpoints, safe
  logging (no document contents, PII or secrets), credential encryption at rest, and Mate tool
  permissions. Record GAP-SEC-01 (header-only auth) status honestly.
- **PAM-039 Performance and reliability:** pagination and indexes on the big tables (documents,
  fields, vouchers, executions, matches), job runner concurrency limits and dead-letter handling,
  large bulk-upload behaviour (e.g. 500 docs), and backup/recovery notes for the document store.
- **PAM-040 End-to-end tests and release readiness:** E2E flows (upload → extract → correct →
  voucher → approve → post → [Tally export] → bank recon → GST 2B recon → reports), the full backend
  suite, and the app build. Update the APP-18 statuses (Built/Partial/Planned) from evidence. Write a
  release-readiness section that walks through **each §16 criterion** with its evidence or blocker.
  Complete the README, CLAUDE.md, the environment example, troubleshooting and the integration guide.

## Test scripts
**Unit**
- UT-PAM-038-01 the log-redaction filter strips GSTINs, PAN, bank account numbers, secrets and
  document text from log records.
- UT-PAM-039-01 coverage gate: line coverage of at least 85% on PAM validation, posting, GST and
  Tally-builder modules (configured in `scripts/test_pam.py`).

**Technical**
- TT-PAM-038-01 the final route-guard sweep: every `/automate` route plus every route the PAM parts
  touched in `connect`/`bank`/`tax` → 401/403 checks. It fails on any unguarded route.
- TT-PAM-038-02 rate limits on upload, extraction, Mate and sync triggers → 429 past the limit.
- TT-PAM-038-03 a safe-logging capture over a full E2E run → no sensitive patterns in the logs.
- TT-PAM-038-04 dependency audit (`pip-audit`, `pnpm audit`, if available). Record the findings;
  high/critical findings block the release.
- TT-PAM-039-01 a load test: bulk upload of 500 documents → all processed or queued with no
  deadlocks, and the job queue drains. Record the timings.
- TT-PAM-039-02 fresh-database install: migrations from zero plus the seed → the app is usable.
  Backup/restore of the document store per the documented procedure.
- TT-PAM-040-L1 (`tally_live`) the full live Tally suite from Part 07 re-runs green on the final build.

**Functional**
- FT-PAM-040-01 the **full E2E regression**: every automated FT spec from Parts 03–12 runs in one
  Playwright suite against the final build.
- FT-PAM-040-02 the golden path in one scenario: upload a purchase invoice → extract → correct →
  voucher → approve → post → sync to Tally `Test` → import a bank statement → reconcile the
  payment → import synthetic 2B → matched → reports reflect all of it.
- FT-PAM-040-03 `apps/automate/tests/functional/RELEASE-CHECKLIST.md`: the manual sign-off steps
  for the user, including checking the Tally Day Book in company `Test`, spot-checking a posted
  journal in the Ledger app, and reviewing the blockers list. Each step has a Pass/Fail column.

## Rule
Do not mark PracAutoMate production-ready while any §16 criterion lacks evidence. A live Tally run,
a real AI/OCR provider, real GSTR-2B files, a malware scanner and real SSO are the likely blockers.
List each one under "Blockers & unverified capabilities".

Finish with the standard end-of-part report plus the §16 criterion-by-criterion verdict.
