# PR-060-final-release-gate — REQUIREMENTS.md

## 1. Purpose

Testable requirements for the final release gate, with the status of each against the working tree on 2026-10-03. Code `FRG`. Status values: `Built`, `Partial`, `Planned`. Evidence paths are real files; nothing was executed.

---

## 2. Scope

The gate script, its two reports, the sign-off checklist, the two pytest files and the generator's verification block. Remediation of upstream findings is out of scope (it is tracked in the owning batch's spec).

---

## 3. Backend / gate logic (`REQ-FRG-BE`)

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-FRG-BE-001 | The gate must require exactly the eight PR-052…PR-059 JSON reports under `docs/audits/` and return `INCOMPLETE` when any is absent. | Built | `REQUIRED_AUDITS`, `load_prior_reports()`, `determine_status()` in `scripts/audit/final_release_gate.py` |
| REQ-FRG-BE-002 | The gate must count findings per severity across all reports using the fixed set `CRITICAL, HIGH, MEDIUM, LOW, INFO`. | Built | `aggregate_findings()`, `SEVERITIES` |
| REQ-FRG-BE-003 | Every CRITICAL/HIGH finding must be listed with `source`, `severity`, `category`, `path`, `message`, `evidence`. | Built | `aggregate_findings()`; `blocking_findings` in the JSON |
| REQ-FRG-BE-004 | A report that cannot be parsed, is not an object, or lacks a `findings` list must count as one CRITICAL finding (`REPORT_PARSE`). | Built | `invalid_report()`, `load_prior_reports()` |
| REQ-FRG-BE-005 | A finding with a missing, empty or unrecognised severity must count as HIGH; a non-object finding must count as CRITICAL. | Built | `aggregate_findings()` |
| REQ-FRG-BE-006 | When a report's summary claims more CRITICAL/HIGH than it lists, the difference must be added as blocking findings (`REPORT_SUMMARY_MISMATCH`). | Built | `aggregate_findings()` |
| REQ-FRG-BE-007 | Status must be derived as INCOMPLETE → BLOCKED (severity) → BLOCKED (check failure) → READY_FOR_SIGNOFF, in that order. | Built | `determine_status()` |
| REQ-FRG-BE-008 | The gate must verify that `app.openapi()` yields at least one path. | Built | `runtime_checks()` |
| REQ-FRG-BE-009 | The gate must verify that the Alembic graph has exactly one head and that it is the latest intended revision. | Partial | `runtime_checks()` only checks two strings in `0051_release_acceptance.py`; tree head is `0053_mockscreen_merge` |
| REQ-FRG-BE-010 | The gate must verify that the PR-050 and PR-051 model files exist. | Built | `runtime_checks()`: `production_readiness_assessment.py`, `release_acceptance.py` |
| REQ-FRG-BE-011 | The gate must verify that release artifacts exist: the sign-off checklist and the three runbooks. | Partial | Only the checklist is checked, by `scripts/P060.ps1` ("PR-060 report existence") and `test_signoff_checklist_exists`; the runbooks are checked by neither, and the gate checks none of them |
| REQ-FRG-BE-012 | The gate must record the results of tsc, backend import, alembic and pytest in its report. | Planned | Results exist only as console output of `P060.ps1` |
| REQ-FRG-BE-013 | The gate must support a reviewed waiver that excludes a named HIGH finding from blocking and lists the waiver in the report. | Planned | No code |
| REQ-FRG-BE-014 | The gate must record each input report's `generated_at` and warn when an input is newer than the gate's last run. | Planned | No code |
| REQ-FRG-BE-015 | Previous gate reports must be preserved (history), not overwritten. | Planned | `main()` overwrites `pr060-final-release-gate.{json,md}` |

---

## 4. Database (`REQ-FRG-DB`)

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-FRG-DB-001 | PR-060 must add no table, column or migration. | Built | No `0052`+ revision belongs to PR-060; `scripts/P060.ps1` writes no migration |
| REQ-FRG-DB-002 | The migration check must read the chain from Alembic (`alembic heads` / script directory), not from a pinned file name. | Planned | `runtime_checks()` pins `0051_release_acceptance.py` |

---

## 5. API (`REQ-FRG-API`)

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-FRG-API-001 | PR-060 must add no HTTP endpoint. | Built | `backend/app/api/router.py` has no PR-060 router |
| REQ-FRG-API-002 | The OpenAPI schema must be generated in-process and the number of paths recorded. | Built | `runtime_checks()`; latest report `paths=374` |

---

## 6. Frontend (`REQ-FRG-FE`)

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-FRG-FE-001 | PR-060 must add no page, route or sidebar entry. | Built | No PR-060 entries in `frontend/src/App.tsx` or `frontend/src/app/navigation.ts` |
| REQ-FRG-FE-002 | The generator must run `npx tsc --noEmit` and fail the batch when it fails. | Built | `scripts/P060.ps1` "Frontend TypeScript" check |
| REQ-FRG-FE-003 | The generator must scan `frontend/src/**/*.ts(x)` for corrupted lines (`^\s*/api/`, `=\s*#`, `https?:/` not followed by `/`). | Built | `scripts/P060.ps1` "Frontend corruption scan" |
| REQ-FRG-FE-004 | A reviewer-facing release-gate screen (status, counts, blockers, checklist links) must exist. | Planned | No page; result is Markdown only |

---

## 7. Security (`REQ-FRG-SEC`)

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-FRG-SEC-001 | The gate must fail closed on untrusted input (see BE-004…006). | Built | Root `SECURITY.md` "Release gate"; `CHANGELOG.md` PR-060 entry |
| REQ-FRG-SEC-002 | Report-sourced strings must not be able to restructure the Markdown report (no newlines, no backticks). | Built | `inline()` |
| REQ-FRG-SEC-003 | The gate must record the commit hash and the identity of the person who ran it. | Planned | Report has `generated_at` only |
| REQ-FRG-SEC-004 | READY_FOR_SIGNOFF must be stated as not equal to production approval in every output. | Partial | `markdown()` "Decision Rule" section and the `P060.ps1` final banner state it; the JSON report has no such field or note |

---

## 8. Audit and evidence (`REQ-FRG-AUD`)

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-FRG-AUD-001 | JSON and Markdown reports must be written to `docs/audits/` with a UTC `generated_at`. | Built | `main()`; current reports dated 2026-10-03T11:31:30Z |
| REQ-FRG-AUD-002 | A production sign-off checklist listing the eight audits, the repository gates, backup/restore, security, UAT, rollback, configuration, monitoring and two owner sign-offs must exist. | Built | `docs/release/PRODUCTION_SIGNOFF_CHECKLIST.md` (25 items) |
| REQ-FRG-AUD-003 | Each checklist item must reference its evidence (file, run, record) when ticked. | Planned | Checklist is static text |

---

## 9. Tenancy (`REQ-FRG-TEN`)

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-FRG-TEN-001 | Tenant-isolation findings from PR-052/054/055/056 must flow into the aggregated counts without filtering. | Built | `aggregate_findings()` copies all severities into `counts` |

---

## 10. Tests (`REQ-FRG-TEST`)

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-FRG-TEST-001 | Tests must cover lowercase, missing, unknown and non-object severities. | Built | `test_gate_blocks_on_lowercase_severity`, `test_gate_blocks_on_missing_or_unknown_severity` |
| REQ-FRG-TEST-002 | Tests must cover summary/listing mismatch and malformed report files. | Built | `test_gate_blocks_when_summary_reports_unlisted_blockers`, `test_gate_treats_malformed_report_as_critical` |
| REQ-FRG-TEST-003 | Tests must cover the clean path to READY_FOR_SIGNOFF and `inline()` sanitisation. | Built | `test_gate_passes_clean_reports`, `test_gate_report_keeps_untrusted_fields_inline` |
| REQ-FRG-TEST-004 | Tests must lock the presence of the gate runner, the checklist text, the two model files and the `0051` chain. | Built | `test_pr060_gate_runner_exists`, `test_signoff_checklist_exists`, `backend/tests/test_release_gate_dependencies.py` |
| REQ-FRG-TEST-005 | Tests must cover `INCOMPLETE` (missing report) and `runtime_checks()` failure paths. | Planned | No test calls `determine_status` with a non-empty `missing` or a failing check |

---

## 11. Documentation (`REQ-FRG-DOC`)

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-FRG-DOC-001 | This folder must hold the 12 standard files and describe the latest gate result without re-running it. | Built | `specs/PR-060-final-release-gate/*.md` (this review) |
| REQ-FRG-DOC-002 | Root `SECURITY.md` and `CHANGELOG.md` must describe the fail-closed behaviour. | Built | `SECURITY.md` "Release gate"; `CHANGELOG.md` line "PR-060 release gate fails closed…" |

---

## 12. Traceability summary

38 requirements in total.

| Status | Count | IDs |
| --- | --- | --- |
| Built | 26 | BE-001…008, BE-010, DB-001, API-001…002, FE-001…003, SEC-001…002, AUD-001…002, TEN-001, TEST-001…004, DOC-001…002 |
| Partial | 3 | BE-009, BE-011, SEC-004 |
| Planned | 9 | BE-012…015, DB-002, FE-004, SEC-003, AUD-003, TEST-005 |
