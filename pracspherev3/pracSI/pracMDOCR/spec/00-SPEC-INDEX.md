# PracMDOCR Specification Index

Status: **v0.1 draft** (2026-10-30) - Scope root: `pracSI/pracMDOCR/`

This folder is the implementation contract for PracMDOCR, the local OCR service of the pracSI suite. The README
states intent; these files define behaviour, boundaries, APIs and acceptance criteria. The first build slice
exists (2026-10-30): requirement statuses are in `02-FUNCTIONAL-REQUIREMENTS.md` (B / P with gaps / PL).
Shared rules come first: repo-root `CLAUDE.md` (hard rules 1-3), `PLATFORM-CONTRACTS.md`, and
`pracSI/SUITE-CONTRACTS.md` (ports, data classes, PII vault, human steps, cross-app calls).

## 1. How to read
- **Normative language.** MUST / MUST NOT / SHOULD / MAY follow RFC 2119.
- **Requirement IDs.** `JOB-` jobs and intake, `PRC-` processing and engines, `MD-` Markdown output, `FLD-` field
  extraction, `CLS-` classification, `REV-` human review, `TPL-` doc-type templates, `RUL-` field rules and
  corrections, `PII-` personal data and vault, `RET-` retention and privacy, `EXP-` export and webhook, `INT-`
  integrations and keys, `AUD-` audit and events, `DSH-` dashboard, `NFR-` non-functional.
- **Status labels.** **B** Built (implemented and tested), **P** Partial (implemented with a stated gap),
  **PL** Planned (not implemented).

## 2. Files
| File | Content |
|---|---|
| 01-PRODUCT-OVERVIEW | purpose, scope, out of scope, personas, boundary with pracAI, PracVault and the business apps |
| 02-FUNCTIONAL-REQUIREMENTS | requirements per module with IDs and status |
| 03-DATA-MODEL | tables, columns, constraints, enumerations |
| 04-API-SURFACE | every route, grant level and key errors |
| 05-OCR-AND-EXTRACTION-RULES | job checklist steps, text-layer test, rendering, Markdown rules, doc types, field formats and validators, confidence, masking, rule safety |
| 06-INTEGRATIONS | PracAuth, PracHub, pracAI (extract, vault), calling apps (submit, webhook), PracVault |
| 07-NON-FUNCTIONAL | performance on the CPU-only host, limits, security, operability |
| 08-ACCEPTANCE-CRITERIA | testable acceptance list |
| 09-OPEN-QUESTIONS | undecided items with defaults |

## 3. Mandatory invariants
1. Processing is local. Files, page images and text MUST NOT be sent to any service outside our own servers. The
   only outbound content calls are to pracAI (extraction, vault), which applies the data-class rules.
2. Every job has `data_class`, `purpose`, `party_ids` (possibly empty) and `retention_until`. A missing
   `data_class` is `personal_sensitive`.
3. For `personal_sensitive` jobs, AI extraction MUST use a local model (`require_local_model: true`); if pracAI
   cannot confirm that, no text is sent.
4. Extracted identifier values are stored only as pracAI vault tokens (`pii:<uuid>`) plus a masked display. Raw
   values MUST NOT be written to the database, logs, outbox events or webhook bodies.
5. Every reveal of a value and every unmasked export writes an audit row with user, reason, purpose and job.
6. Source files, page images, page text and Markdown are encrypted at rest and deleted when `retention_until`
   passes, unless a legal hold is set.
7. A job is a checklist, not a pipeline (root hard rule 3): steps are shown with "n / total done", a failed step
   can be retried alone, any step can be marked done by hand, and only a step's own missing evidence blocks it.
8. Rules learn from corrections only through an admin's explicit promotion; nothing changes extraction behaviour
   automatically.
9. No AGPL code in the backend (PyMuPDF is excluded). Each OCR engine and its licence is in the decisions log.
10. Every state change writes `audit_logs` and an `outbox` row in the same transaction.
