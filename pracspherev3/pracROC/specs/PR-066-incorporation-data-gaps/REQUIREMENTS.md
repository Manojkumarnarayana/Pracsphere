# PR-066-incorporation-data-gaps — REQUIREMENTS.md

## 1. Functional Requirements

| ID | Requirement | Status |
| --- | --- | --- |
| REQ-IDG-RT-001 | `#companies`, `#company` and `#company/` redirect to `#entities` | Built |
| REQ-IDG-RT-002 | `#companies/new` redirects to `#entities/new` | Built |
| REQ-IDG-RT-003 | `#companies/<uuid>` redirects to `#company/<uuid>`; workspace routes are matched first | Built |
| REQ-IDG-CL-001 | `entities.category`, `entity_class`, `sub_category`, `listing_status` are the single source of truth | Built |
| REQ-IDG-CL-002 | Edit Company Master writes them through `PATCH /entities/{id}` with history and keeps the profile copies equal | Built |
| REQ-IDG-CL-003 | The edit form opens with the entity value, falling back to the profile value | Built |
| REQ-IDG-CL-004 | Migration backfills profile values into empty entity columns; conflicting values are left and listed | Built |
| REQ-IDG-CL-005 | Every reader (Overview, comparison, MCA lookup, `company_subtype`) uses the same values | Built |
| REQ-IDG-AD-001 | Structured registered / corporate office fields in Edit Company Master and Add Entity, with PIN / state check | Built |
| REQ-IDG-AD-002 | Address update endpoint writing `company_master_history` and `company_office_history` (INC-22 form and SRN) | Built |
| REQ-IDG-AD-003 | `district` on `entity_addresses` and `company_office_history`; `is_primary` per type; deterministic `pick_address` | Built |
| REQ-IDG-AD-004 | Backfill one open office-history row per current address; office on the Overview and history on Company Master | Built |
| REQ-IDG-AE-001 | Add Entity takes category, class, sub-category, listing status, NIC, registered office, email, phone, Udyam | Built |
| REQ-IDG-AE-002 | CIN decoder service and endpoint (listing, NIC, state incl. TS/TG, year, ownership, registration number) | Built |
| REQ-IDG-AE-003 | ROC master `compliance-rules/company/roc-offices.json` served by an endpoint and used by every ROC input | Built (data unverified, `verified_by` null) |
| REQ-IDG-AE-004 | Migration normalises existing ROC values by alias, with history; unmatched values left and listed | Built (0071) |
| REQ-IDG-SH-001 | Subscribers to Memorandum allotment: transaction, folio, member since, distinctive numbers, MGT-1 entry | Built |
| REQ-IDG-SH-002 | Per-company folio prefix / next number and distinctive-number series | Built (`folio_numbering` master, `certificate_numbering` series) |
| REQ-IDG-SH-003 | "Record subscribers' allotment" for an ACTIVE profile with holdings | Built |
| REQ-IDG-SH-004 | Controlled promoter status everywhere it is set and read; Add Shareholder with first membership | Built |
| REQ-IDG-DN-001 | "DIN not recorded" badge on director list, details and Overview Key People | Built |
| REQ-IDG-DN-002 | Computed `open_issues` on `GET /entities/{id}/overview` | Built |
| REQ-IDG-DN-003 | Director / shareholder person link by PAN and name, backfilled; merged Key People card | Built (0072) |
| REQ-IDG-UP-001 | Multi-file upload with per-file progress and retry, staying in the workspace | Built |
| REQ-IDG-UP-002 | `SearchSelect` + "Other…" wrapper replacing the AutoComplete fields | Built (pick-from-a-list fields; free-text-with-suggestion fields kept, see README) |
| REQ-IDG-UP-003 | `useFormCodeOptions` backed by a backend form catalogue independent of the import script | Built |
| REQ-IDG-IM-001 | Import from incorporation documents: type detection, rule-based parsers, review, idempotent apply | Built (0073) |
| REQ-IDG-IM-002 | Both entry points run the duplicate guard; a matching company is offered as the import target | Built |
| REQ-IDG-IM-003 | Review shows extracted and current value, source document, page and excerpt; per-field accept / correct / reject; no overwrite without a decision | Built |
| REQ-IDG-IM-004 | Optional Udyam number from a Udyam Registration Certificate | Built |

## 2. Non-functional Requirements

| ID | Requirement | Status |
| --- | --- | --- |
| REQ-IDG-NF-001 | Existing data kept intact; schema and data changes only through Alembic migrations | Built (0069, 0070, 0071, 0072, 0073) |
| REQ-IDG-NF-002 | Master changes audited in `company_master_history` | Built (items 2, 1, 3) |
| REQ-IDG-NF-003 | No client documents, PAN, DIN or address in the repository | Built (all items; item 6 tests use synthetic PDFs built to the real layout, `tests/fixtures/incorporation_documents.py`) |

## Related

[SPEC.md](SPEC.md) · [CHECKLIST.md](CHECKLIST.md)

_Last reviewed: 2026-10-27._
