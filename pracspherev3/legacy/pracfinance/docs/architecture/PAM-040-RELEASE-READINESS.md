# PAM-040 End-to-end tests and release readiness

Status: **Done** 2026-10-11 (the release is **not signed off and not production-ready**; FT-PAM-040-03, the manual checklist, is Blocked until a person does it) · Part 13 · Requirements: PAM-DEP-03, PAM-DEP-07, PAM-TLY-20, PAM-TST-05, PAM-TST-07 and the sixteen acceptance criteria of the vision · New decisions: Q1 to Q7 in [PAM-000-DECISIONS](PAM-000-DECISIONS.md) · No migration · Builds on every earlier batch; the verdict is [APP-18 section 16](../../spec/APP-18-AUTOMATE.md)

## What exists now
- **The golden path in one scenario** (`apps/automate/tests/e2e/pam-040.spec.ts :: FT-PAM-040-02`). A purchase invoice of 15 May 2026 is uploaded and read, a field is corrected in the review and the document verified, a voucher is drafted from it, validated, submitted, approved by a second person and posted through the Ledger engine (a balanced journal of 11,800), sent to Tally (which holds exactly one voucher dated 15 May with the four entries), a receipt and the payment are posted, the bank statement that holds both is imported and reconciled to "completed" with a nil difference, the GSTR-2B that lists the invoice is imported and the invoice is "matched", and the reports count all of it. It drives the screens a person works in and uses the application's own API only for set-up that other specs prove screen by screen (decision Q2). It passed against the in-process Tally and against the **live** company `Test` (run `3qu14z`), in about 20 seconds either way, and `TT-PAM-040-L1` read Tally back afterwards and found nothing of any run.
- **The whole suite against the built application** (`python scripts/test_pam.py --tier functional --final-build`, Q1): the runner builds the app (`tsc -b && vite build`), serves the `dist` with `vite preview`, and runs every spec of Parts 03 to 13. The run also fails if the server's log contains a "Logging error" block.
- **The live Tally suite re-run on the final build** (`--tally-live` on the whole run): the live cases of Part 07 (`TT-PAM-019-L1` to `TT-PAM-022-L2`), `TT-PAM-031-L1`, `FT-PAM-021-01`, `FT-PAM-022-*`, the golden path and `TT-PAM-040-L1`. The result and the state of company `Test` afterwards are in the tracker's Live runs.
- **Keep and clean** (Q3): `PAM_TALLY_KEEP=1` leaves a live run's objects in `Test` so a person can look at the Day Book; `PAM_TALLY_CLEAN_RUN=<runid>` with `FT-PAM-040-04` removes exactly that run's. Both were used once (run `3qvag5`); in between, `TT-PAM-040-L1` correctly failed on the leftovers, and passed again after the clean-up.
- **Documentation** (Q7): the README (install, environment table, tests, operations, integrations, troubleshooting), `CLAUDE.md` (the security and operations rules), `backend/.env.example` (all 68 settings, secrets empty), [install](../operations/PAM-INSTALL.md), [document store backup](../operations/PAM-DOCUMENT-STORE-BACKUP.md), [troubleshooting](../operations/PAM-TROUBLESHOOTING.md) and the [integration guide](../integrations/PAM-INTEGRATION-GUIDE.md). `TT-PAM-040-11` fails when a setting is undocumented, a secret has a value in the example, a guide is missing or lacks the topics an operator meets, or the README still says the app is under construction.
- **The release checklist** ([RELEASE-CHECKLIST.md](../../apps/automate/tests/functional/RELEASE-CHECKLIST.md)): the steps only a person can do (real authentication, a scanner that answers, an AI key called once, a real GSTR-2B, a reviewed rule pack, the Day Book, a restore of a backup, a fresh install, rate limits, logs), each with a Pass/Fail column. Every cell is empty.

## The verdict, criterion by criterion
Section 16 of the vision lists sixteen criteria. [APP-18 section 16](../../spec/APP-18-AUTOMATE.md) gives each its evidence and its limit; in short:

| Verdict | Criteria |
|---|---|
| **Met** (6) | 1 integrates into PracFinance; 5 vouchers can be prepared and validated; 6 posting follows authorization policies; 11 automation rules run reliably; 13 reporting works from real system data; 14 the automated tests pass |
| **Met with a recorded limit** (7) | 3 documents are uploaded and processed (no scanner); 4 extraction is reviewed and corrected (the model step never ran against a provider); 7 integrations run through secure connectors (two adapters, the agent unverified over a network); 9 bank reconciliation works (real bank PDFs unverified); 10 GST reconciliation is deterministic (only synthetic files, rule pack unreviewed); 12 Mate returns traceable results (scripted models only); 15 documentation and deployment procedures exist (never deployed to a server) |
| **Partly met** (2) | 2 authentication and company isolation (isolation is met, authentication is the header, GAP-SEC-01); 8 Tally synchronisation validated against real environments (one release, one company, no network agent, no Day Book look) |
| **Completed, and found the blockers** (1) | 16 the security and operational readiness reviews (PAM-038, PAM-039) |

**PracAutoMate is not production-ready.** The blockers are real authentication, a malware scanner, an AI provider key (or a written decision to run without AI), a real GSTR-2B file, a reviewed GST rule pack, a person's look at the Tally Day Book and the signed checklist. Nothing in the repository, the tracker or the documents says anything else, and no capability is called verified without a recorded run.

## What the last runs found and fixed
- The first full run of Part 13 found that the new log filter broke uvicorn's access log (1,620 "Logging error" blocks) and, through the slowdown, two functional timeouts; the runner now fails a run that has any (PAM-038).
- A long traceback was being replaced by its length like a pasted message; tracebacks are now masked but kept (PAM-038).
- The document store tool crashed on a row whose storage key the store could not have made; it now reports `invalid_key` (PAM-039, found by the full technical tier, not by the test written for it).
- The golden path first asserted the voucher and Tally reports over the month of the invoice; those reports count by the day a record was created, so the assertion now uses the financial year for them and the month for bank lines and GST (a wrong assumption of the test, not of the product).

## Not verified, not built
- Everything in the verdict's blockers.
- The golden path uses synthetic documents whose figures agree by construction; a real company's invoices, statement and GSTR-2B will disagree in ways no test here imagined, and that is what the exceptions, the review centre and the reconciliation exist for.
- The final build is `vite preview` of the production bundle, not a deployment behind a real web server.
- The live Tally evidence is TallyPrime 7.1 (build 29327) on this machine and company `Test`.
