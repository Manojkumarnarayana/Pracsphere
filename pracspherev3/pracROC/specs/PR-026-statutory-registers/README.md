# PR-026-statutory-registers — README.md

## Overview

**PR-026 — Statutory Registers** is the company-secretarial record of the registers an entity must keep under the Companies Act, 2013: the register of members (MGT-1), the directors' interest disclosures and related registers (MBP-1 to MBP-4), renewed and duplicate share certificates (SH-2), charges (CHG-7), share transfer and transmission, directors and KMP, deposits and securities.

In the core platform flow it is the step after filing: `MCA filing → SRN / challan / acknowledgement → Statutory register update → Audit trail`. A register is the permanent, inspectable statement of who holds what, who is interested in what and what is charged. It must agree with the underlying masters and filings.

What exists today is a **generic, metadata-driven foundation**: one `statutory_registers` row per register kept by an entity, free-form `statutory_register_entries` rows under it and a `statutory_register_history` event list that also records entry additions and the values an entry change replaced. Twelve tenant-scoped endpoints give create / read / patch over those tables plus a dashboard roll-up and a cross-register entry list. Five wired screens use the data: a read-only dashboard and register-details view, and dedicated MGT-1, MBP-1 and CHG-7 screens that list entries and add new ones. None of the twelve registers named in the master plan has a backend definition, validation, builder or export: the MGT-1, MBP-1 and CHG-7 column layouts exist only as constants in frontend page components, and no other module writes to a register.

---

## Specification ID

```text
PR-026
```

Module code used in requirement IDs: `SREG`.

---

## Status

Status values: `Built` (present in the working tree), `Partial` (present but incomplete against this spec), `Planned` (not present). Nothing was executed in this review.

| Area | Status | Evidence |
|---|---|---|
| Register, entry and history models | Built | `backend/app/models/statutory_register.py`, `statutory_register_entry.py`, `statutory_register_history.py` |
| Migration | Built | `backend/migrations/versions/0026_statutory_registers.py` |
| Pydantic schemas | Built | `backend/app/schemas/statutory_registers.py` |
| Register CRUD (list, create, read, patch) | Built | `backend/app/api/v1/statutory_registers.py` |
| Entity and financial-year linkage with same-tenant validation on create | Built | `validate_entity_and_fy` in the router |
| Financial-year validation on patch | Planned | `update_register` sets `financial_year_id` without calling `validate_entity_and_fy` |
| Entry list / create / patch with JSON-object payload check | Built | `create_register_entry`, `update_register_entry`, `validate_payload_json` |
| Register summary (entry counts by status and source, last activity) | Built | `GET /api/v1/registers/summary` |
| Cross-register entry list by code or type | Built | `GET /api/v1/register-entries` |
| Register history (create, status change, manual) | Partial | No actor column; non-status register edits are not recorded |
| Entry history (`ENTRY_ADDED`, `ENTRY_UPDATED` with replaced values) | Partial | Stored as rows of the register history keyed by entry id; no actor |
| Register-type vocabulary (MGT-1, MBP-1…4, SH-2, CHG-7, …) | Planned | `register_type` and `register_code` are free text, upper-cased only |
| Per-register structured entry formats (versioned definitions) | Planned | `payload_json` must be a JSON object; its fields are unconstrained |
| Automatic register update from masters, share-capital transactions and filings | Planned | No other module imports the register models |
| Rebuild, export (Excel / PDF) and print | Planned | No code |
| Maker-checker on register entries | Planned | Any tenant admin writes directly |
| Registers Dashboard `#registers` | Partial | Wired to the summary route; mock cards, filters, columns and CSV export; health derived client-side; no rebuild, PDF / Excel export or print |
| Register Details `#registers/<id>` | Partial | Wired, read-only; no error state, raw ids and JSON, payload particulars and per-entry history not shown |
| MGT-1, MBP-1, CHG-7 screens | Partial | Wired through `frontend/src/pages/registers/components/RegisterView.tsx`: entry list, cards, filters, add-entry form, CSV export; no edit / correction; layouts hard-coded in the page components (platform rule 1) |
| Frontend API client | Partial | `frontend/src/api/statutoryRegisters.ts`: six read functions plus `createRegister` and `createRegisterEntry`; no `PATCH` or entry-history function |
| Backend tests | Partial | `backend/tests/test_statutory_register_models.py` (3 constructor tests), `backend/tests/test_meetings_registers_llp.py` (7 handler tests with a fake session) |
| HTTP-level API, tenant-isolation, authorization and frontend tests | Planned | None exist for this module; `frontend/src/app/routes.test.tsx` only checks that sidebar hashes resolve |

---

## Scope

- Register master: one row per register kept by an entity, with register code, type, name and statutory reference.
- Register types named in the master plan: MGT-1, MBP-1, MBP-2, MBP-3, MBP-4, SH-2, CHG-7, share transfer, share transmission, directors / KMP, deposits, securities.
- Entity linkage (mandatory) and financial-year linkage (optional).
- Register entries: entry number, effective date, party name and reference, entry type, JSON payload, source reference, sort order, status, notes.
- Source / reference metadata that ties an entry to the record or filing that caused it.
- Activity history for a register and its entries.
- Tenant-scoped APIs.
- Registers Dashboard, Register Details, and the dedicated MGT-1, MBP-1 and CHG-7 screens.
- Migration and tests.

---

## Out of Scope

- The master data that registers are derived from: directors and KMP ([PR-009-directors-kmp](../PR-009-directors-kmp/README.md)), shareholders and holdings ([PR-010-shareholders](../PR-010-shareholders/README.md)), share-capital transactions including transfers ([PR-027-share-capital](../PR-027-share-capital/README.md)), share certificates ([PR-028-share-certificates](../PR-028-share-certificates/README.md)).
- The register of filed forms, which is a filing log and not a statutory register — [PR-021-filing-register](../PR-021-filing-register/README.md). It shares the word "register" and nothing else.
- Charge creation, modification and satisfaction filings (CHG-1, CHG-4, CHG-9) — [PR-020-event-filing](../PR-020-event-filing/README.md).
- Meetings, resolutions and minute books — [PR-024-meetings](../PR-024-meetings/README.md), [PR-025-resolutions-minutes](../PR-025-resolutions-minutes/README.md).
- LLP-specific records — [PR-029-llp-compliance](../PR-029-llp-compliance/README.md).
- Document storage for signed disclosures and supporting evidence — [PR-013-documents](../PR-013-documents/README.md).
- Cross-entity MIS on register health — [PR-039-mis-reports](../PR-039-mis-reports/README.md).
- The DSC register and the fixed-asset register, which belong to PR-023 and PR-032.

---

## Dependencies

**Upstream (this batch builds on):**

| Batch | What PR-026 uses |
|---|---|
| [PR-002-authentication](../PR-002-authentication/README.md) | `get_current_user` (Bearer token) |
| [PR-003-tenancy](../PR-003-tenancy/README.md) | `get_tenant_context`, `X-Tenant-ID`, `tenants.id` foreign keys |
| [PR-006-entity-master](../PR-006-entity-master/README.md) | `entities.id` — every register belongs to an entity |
| [PR-012-financial-year](../PR-012-financial-year/README.md) | `entity_financial_years.id` — optional financial-year linkage |
| [PR-025-resolutions-minutes](../PR-025-resolutions-minutes/README.md) | Migration chain only: `0026_statutory_registers` revises `0025_resolutions_minutes` |

**Downstream (relies on this batch):**

| Batch | Reliance |
|---|---|
| [PR-027-share-capital](../PR-027-share-capital/README.md) | Migration `0027_share_capital` revises `0026_statutory_registers`. Target: allotments, transfers and transmissions post entries to MGT-1 and the transfer register. Not wired |
| [PR-028-share-certificates](../PR-028-share-certificates/README.md) | Target: renewed and duplicate certificates post entries to SH-2. Not wired |
| [PR-009-directors-kmp](../PR-009-directors-kmp/README.md) | Target: appointments and MBP-1 disclosures feed the directors / KMP register and the MBP-1 screen. Not wired |
| [PR-010-shareholders](../PR-010-shareholders/README.md) | Exposes its own computed `GET /api/v1/shareholders/register`; target: one reconciled MGT-1. Not wired |
| [PR-022-srn-challan-ack](../PR-022-srn-challan-ack/README.md) | Target: an approved filing with an SRN triggers the register update. Not wired |
| [PR-053-integration-e2e-hardening](../PR-053-integration-e2e-hardening/README.md) | `scripts/audit/integration_e2e_audit.py` lists `statutory_registers.py` in the flow "Meetings -> Resolutions -> Registers"; the check is module existence, not data flow |

---

## As-Built Implementation Map

| Layer | Path |
|---|---|
| Models | `backend/app/models/statutory_register.py` (`StatutoryRegister`), `backend/app/models/statutory_register_entry.py` (`StatutoryRegisterEntry`), `backend/app/models/statutory_register_history.py` (`StatutoryRegisterHistory`) |
| Model registration | `backend/app/models/__init__.py` (imports all three) |
| Migration | `backend/migrations/versions/0026_statutory_registers.py` |
| Schemas | `backend/app/schemas/statutory_registers.py` (10 models) |
| Router | `backend/app/api/v1/statutory_registers.py` (12 routes), registered in `backend/app/api/router.py` with prefix `/api/v1` |
| Frontend pages | `frontend/src/pages/registers/RegistersDashboardPage.tsx`, `frontend/src/pages/registers/RegisterDetailsPage.tsx`, `frontend/src/pages/registers/Mgt1RegisterPage.tsx`, `Mbp1RegisterPage.tsx`, `Chg7RegisterPage.tsx` (all wired) |
| Shared register screen | `frontend/src/pages/registers/components/RegisterView.tsx` |
| Frontend API client | `frontend/src/api/statutoryRegisters.ts` |
| Routes | `frontend/src/App.tsx` — `#registers`, `#registers/mgt-1`, `#registers/mbp-1`, `#registers/chg-7` (static), `#registers/<id>` (pattern) |
| Sidebar | `frontend/src/app/navigation.ts` — group `registers` ("Statutory Registers") with four children |
| Tests | `backend/tests/test_statutory_register_models.py`, `backend/tests/test_meetings_registers_llp.py` (register tests share the file with LLP tests) |
| Generator script | `scripts/P026.ps1` (record of what the batch originally wrote; the router, schemas and tests have since been extended, so the working tree is authoritative) |

Scaffold files that carry a similar name and hold only a one-line comment: `backend/app/models/register.py`, `backend/app/api/v1/registers.py` (not registered in `router.py`) and `backend/app/services/registers/__init__.py`. The real code is in the `statutory_register*` files above.

---

## Known Gaps

1. **No register is actually implemented as a register.** The master plan asks for MGT-1, MBP-1 to MBP-4, SH-2, CHG-7, transfer, transmission, directors / KMP, deposits and securities. The code stores any `register_type` string and any JSON object in `payload_json`. No register has prescribed columns, required fields or a rendering format, and there is no versioned definition that could supply them.
2. **Registers are not updated by anything.** No module imports `StatutoryRegister` or `StatutoryRegisterEntry` other than the router. An allotment, a transfer, a director appointment or an approved filing does not create an entry; entries exist only if an admin posts them, either through the API or with the Add Entry form of the MGT-1, MBP-1 and CHG-7 screens.
3. **Two MGT-1 representations.** PR-010 computes a register of members from shareholder tables (`GET /api/v1/shareholders/register`); this module stores member entries independently. Nothing reconciles them.
4. **History has no actor.** No table stores the acting user or request id. Register edits other than a status change (name, reference, notes, financial year) are not recorded. The manual history route accepts any `event_type`, including the names of system events.
5. **Entries are corrected in place.** `PATCH /api/v1/register-entries/{entry_id}` overwrites the row; the replaced values survive only as JSON in `statutory_register_history.notes`. There is no strike-off, no versioning and no approval step.
6. **`financial_year_id` is not validated on patch.** `update_register` assigns the value straight from the request; a financial year of another entity or tenant is rejected on create but accepted on update. `null` for `status` or `register_name` on the same route is not rejected and reaches a `NOT NULL` column.
7. **Source and party references are strings.** `source_reference_id` and `party_reference_id` are `String(120)` with no foreign key and no existence check.
8. **No vocabulary or lifecycle.** `status` on registers and entries, `register_type`, `entry_type` and history `event_type` accept any string. The UI writes its own status values (`PENDING_UPDATE`, `CEASED`, `PENDING`, `RECEIVED`, `EXPIRED`, `OPEN`, `MODIFIED`, `SATISFIED`, `CLOSED`) and the dashboard derives health from status text with regular expressions; the backend knows none of these values.
9. **No permission codes and no maker-checker.** Mutations require `membership_role` in `{owner, admin, superuser}` through a local `require_admin`; `core/permissions.py` and `core/rbac.py` are not used and no `registers.*` code is seeded. Reads are tenant-wide with no PII masking.
10. **Lists are unbounded.** None of the six list handlers paginates; `GET /api/v1/register-entries` without filters returns every entry in the tenant (two Medium findings for this module in `docs/audits/pr057-performance-query-hardening.md`).
11. **No rebuild, export or print.** The dashboard mock requires Rebuild Register, Export Excel, Export PDF and Print Register; inspection copies and extracts are a core use of a statutory register.
12. **Frontend hard-codes register layouts and cannot correct entries.** The MGT-1, MBP-1 and CHG-7 columns, statuses and statutory citations are constants in the page components (platform rule 1). Entries can be added but not edited, struck off or reviewed; Add Entry is shown to users the backend rejects; register creation is implicit on the first entry and not atomic with it. The details page has no error state and shows raw UUIDs and JSON (two Low findings in `docs/audits/pr058-frontend-ux-accessibility.md`). No rebuild, PDF / Excel export or print; CSV only.
13. **No delete or close**, and `CASCADE` from `entities` and `tenants` can remove statutory records.
14. **Tests stop at the handler boundary.** Constructor tests and fake-session handler tests exist; no HTTP, database, tenant-isolation, authorization or frontend test.
15. **PR-066 (item 4): first generated entries.** Recording the subscribers to the Memorandum creates the company's MGT-1 register when it has none (`ensure_mgt1_register`, same code, type, name and citation as the MGT-1 screen, with a `REGISTER_CREATED` history row) and one MEMBER entry per subscriber: folio as `entry_number`, incorporation date, `party_reference_type` `SHAREHOLDER`, `source_reference_type` `SHARE_CAPITAL_TRANSACTION` pointing at the allotment, and `payload_json` with the MGT-1 fields (shares, distinctive numbers, `member_type`, address, PAN, nominal value, amount paid, mode of acquisition), plus `ENTRY_ADDED` history. Gap 2 therefore no longer holds for the subscribers' allotment; other events still write nothing. The MGT-1 screen's Member Type now offers PROMOTER, PROMOTER_GROUP and NON_PROMOTER, and its Promoter Holding counts both promoter values.
16. **Charges register (2026-10-31, migration `0086_company_charges`).** `company_charges`, `company_charge_events`,
    `company_charge_event_steps` and `company_charge_history` hold the register of charges (`backend/app/api/v1/charges.py`,
    `backend/app/services/charges/engine.py`). Creating, modifying or satisfying a charge opens a CHG-1 / CHG-4 checklist with due
    date and additional-fee window from `compliance-rules/charges/charge-filing.parameters.json`; steps are ticked in any order, the
    upload step needs a document, review needs a prepared form and a different person, filing needs the review and an SRN (write-once,
    also recorded in the filing register with `record_source CHARGES`). Every change refreshes the company's CHG-7 register entry
    (`source_reference_type COMPANY_CHARGE`), so gap 2 no longer holds for charges. Writes need `charges.write` (seeded in 0081).
    Still open: CHG-9 (debentures), charges registered by the charge holder, s.87 condonation work, fee estimates, print of the
    CHG-7 register, and reconciling with the imported "Index of Charges" company master; manual CHG-7 entries made before this
    engine are not shown on the CHG-7 screen (they stay in the register history).

---

## Mock Screens

| Mock image | Prompt | As-built page |
|---|---|---|
| `specs/mockscreens/09-registers/9.4 registers-dashboard.png` | [registers-dashboard.md](../mockscreens/prompts/09-registers/registers-dashboard.md) | `RegistersDashboardPage.tsx` — wired; cards, filters and columns of the mock except export status; no Rebuild, Export PDF or Print |
| `specs/mockscreens/09-registers/9.3 register-of-members-mgt-1.png` | [register-of-members-mgt-1.md](../mockscreens/prompts/09-registers/register-of-members-mgt-1.md) | `Mgt1RegisterPage.tsx` — wired through `RegisterView`; no share-class / date-range filter, Open Member or Print |
| `specs/mockscreens/09-registers/9.2 mbp-1-register.png` | [mbp-1-register.md](../mockscreens/prompts/09-registers/mbp-1-register.md) | `Mbp1RegisterPage.tsx` — wired through `RegisterView`; no director / FY filter, Open Disclosure or Request MBP-1 |
| `specs/mockscreens/09-registers/9.1 chg-7-register.png` | [chg-7-register.md](../mockscreens/prompts/09-registers/chg-7-register.md) | `Chg7RegisterPage.tsx` — fed by the charges engine (`/api/v1/charges`): charges table, status / exposure panels, CHG-1 / CHG-4 checklist per event, record charge / modification / satisfaction / filing; no date-range filter or View Form |

`RegisterDetailsPage.tsx` (`#registers/<id>`) has no dedicated mock; it is the generic view opened from the dashboard table and from "Open Register History" on the dedicated screens.

---

## Document Index

| File | Content |
|---|---|
| [README.md](README.md) | Overview, status, implementation map, known gaps |
| [SPEC.md](SPEC.md) | Domain model, register catalogue, business rules, architecture, platform-rule compliance |
| [REQUIREMENTS.md](REQUIREMENTS.md) | Numbered `REQ-SREG-*` requirements with status |
| [ACCEPTANCE.md](ACCEPTANCE.md) | Acceptance criteria and sign-off |
| [API.md](API.md) | The twelve endpoints, schemas, errors, planned endpoints |
| [DATABASE.md](DATABASE.md) | Tables, columns, keys, indexes, integrity gaps |
| [FRONTEND.md](FRONTEND.md) | Routes, screens, API calls, mock mapping, gaps |
| [BACKEND.md](BACKEND.md) | Module layout, handlers, rules enforced, planned services |
| [SECURITY.md](SECURITY.md) | Tenant isolation, authorization matrix, threats, gaps |
| [TESTING.md](TESTING.md) | Test inventory, required tests, commands, smoke script |
| [MIGRATION.md](MIGRATION.md) | Revision `0026_statutory_registers`, upgrade / downgrade |
| [CHECKLIST.md](CHECKLIST.md) | Implementation checklist from static review |

---

## Related Documentation

- [docs/secretarial/statutory-registers.md](../../docs/secretarial/statutory-registers.md)
- [docs/secretarial/share-certificates.md](../../docs/secretarial/share-certificates.md)
- [docs/roc/charge-events.md](../../docs/roc/charge-events.md)
- [docs/roc/capital-events.md](../../docs/roc/capital-events.md)
- [docs/roc/director-events.md](../../docs/roc/director-events.md)
- [docs/architecture/multi-tenancy.md](../../docs/architecture/multi-tenancy.md)
- [docs/database/audit.md](../../docs/database/audit.md)
- [docs/api/errors.md](../../docs/api/errors.md)
- [docs/api/pagination.md](../../docs/api/pagination.md)
- [DESIGN.md](../../DESIGN.md) — look and feel for the register screens
- [SECURITY.md](../../SECURITY.md) — platform authentication and authorization behaviour
