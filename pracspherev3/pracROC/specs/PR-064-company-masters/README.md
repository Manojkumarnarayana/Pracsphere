# PR-064 Company masters (registry masters, keyboard entry, JSON import)

Status: **Built** (2026-10-09). Follows PR-063 (company workspace) Phase 2 "masters".

## Why

A comparison with ComplyRelax's company masters (Company, Director/KMP, Employee, Authorized Signatory, Index of
Charges, Capital Structure, Shareholder, Share Certificate, Debenture, Auditor, RTA) showed PracROC had no records for
charges, debentures, the RTA / ISINs, authorized signatories, employees, committees, the capital history and calls,
certificate numbering, guarantee membership, or the company's registrations (GST per state, licences, trademarks,
previous names and CINs). The workspace Auditors tab was a placeholder and the Charges tab only showed CHG-7 register rows.

Two product decisions came with it:

- **Data-entry first.** Forms are dense, low-distraction and fully keyboard driven, the way practice software feels:
  small labels, compact controls, the focused field highlighted, Enter to move on, Ctrl+S to save.
- **JSON import.** Every master can be exported as a preset JSON template (with the company's current records), edited,
  pasted back, checked and imported. ComplyRelax has no equivalent.

## What was built

### Master registry (`backend/app/services/company_masters/registry.py`)

19 masters, each defined once (fields, types, required, options, cross-field rules, unique keys, record limits,
computed values). The same definition drives server validation, the form the frontend renders and the JSON template;
no master is hard-coded in a UI component.

| Workspace tab | Masters | Company | LLP |
| --- | --- | --- | --- |
| Committees | `committees`, `committee_members` (member's committee is a reference) | yes | - |
| Authorized Signatories | `authorized_signatories` | yes | yes |
| Employees | `employees` | yes | yes |
| Debentures | `debenture_holders` (MGT-7 holder categories) | yes | - |
| Auditors | `auditors` (statutory / secretarial / cost / internal, tenure) | yes | yes |
| Capital Records | `capital_events`, `capital_calls`, `certificate_numbering`, `membership_types`, `guarantee_events` | yes | - |
| Index of Charges | `charges` | yes | yes |
| RTA & ISIN | `rta` (one record), `isins` | yes | - |
| Registrations | `gst_registrations` (GSTIN state code checked), `business_registrations`, `trademarks`, `previous_names`, `previous_cins` | yes | mostly |

Masters that already had tables (company profile, directors, shareholders, share classes, certificates, financial
years) are unchanged and keep their own screens.

Validation (`validation.py`): PAN, CIN / LLPIN, DIN, GSTIN, ISIN, email and phone formats; dates as YYYY-MM-DD or
DD/MM/YYYY (stored ISO); amounts accept Indian grouping ("5,00,000"); selects are case-insensitive; **unknown keys are
errors**, so a typo in imported JSON is caught rather than dropped. Rules include "satisfied charge needs a
satisfaction date", date ordering, amount = shares x face value (filled in when blank), received <= total call,
trademark class 1-45.

### One write path: plan, then apply (`service.py`)

A form save and a JSON import both call `plan_changes` (validate every row; check uniques across the final state,
record limits and references; follow renames of referenced records) and then `apply_plan` only if the plan has no
errors. Imports are therefore all-or-nothing. Renaming a committee updates its members; deleting a committee that still
has members is refused.

### API (`backend/app/api/v1/company_masters.py`)

| Method | Path | Notes |
| --- | --- | --- |
| GET | `/api/v1/company-masters/definitions` | Registry for the form renderer |
| GET | `/api/v1/entities/{id}/masters/summary` | Record count per master |
| GET | `/api/v1/entities/{id}/masters/{key}/records` | List |
| POST | `/api/v1/entities/{id}/masters/{key}/records` | `{data}`; 422 carries the row report |
| PATCH | `/api/v1/entities/{id}/masters/{key}/records/{rid}` | Full record data |
| DELETE | `/api/v1/entities/{id}/masters/{key}/records/{rid}` | |
| GET | `/api/v1/entities/{id}/masters/template?keys=a,b` | JSON template: current records with ids, or one blank row |
| POST | `/api/v1/entities/{id}/masters/import?dry_run=true\|false` | Check or apply |

Reads: any tenant member. Writes: owner / admin / superuser (same rule as the company master). Every created, updated
or deleted record writes a `SecurityAuditEvent` (`COMPANY_MASTER_RECORD_*`, module `COMPANY_MASTERS`, before/after
JSON, `via form` or `via json-import`).

### JSON template format

```json
{
  "format": "pracroc.company-masters",
  "version": 1,
  "entity": { "id": "<entity uuid>", "name": "...", "cin": "..." },
  "mode": "upsert",
  "masters": {
    "charges": {
      "label": "Index of Charges",
      "fields": { "charge_id": "Charge ID · text · required", "...": "..." },
      "records": [ { "id": "<existing id>", "charge_id": "100234567", "status": "Open", "...": "..." } ]
    }
  }
}
```

- Keep `id` to update a row; omit it to add one. `"_delete": true` on a row with an id deletes it.
- `mode` `replace` (top level or per master) also deletes rows missing from the list. Default `upsert` never deletes.
- A blank row imported untouched is skipped; `fields` and `label` are guides and ignored.
- A template copied from another company is refused (`entity.id` must match).
- A bare `{"master": "charges", "records": [...]}` is accepted too. At most 2,000 rows per import.

### Database

Migration `0065_company_master_records`: table `company_master_records` (tenant, entity, `master_key`, `data_json`,
`position`, created/updated by, timestamps; index on tenant + entity + master). Audit head pin moved to 0065.

### Frontend (`frontend/src/features/company-masters/`)

- `MasterGroupView` renders a registry tab: master switch, list, entry panel and JSON drawer. **N** = new entry,
  **J** = JSON import (ignored while typing). Double-click a row to edit.
- `EntryPanel`: inline (not a modal), four-column grid in form order with section rules. **Enter** moves to the next
  field (a select with a value moves on; an empty or open select keeps Enter for choosing); Enter on the last field
  saves; **Ctrl+S** save, **Ctrl+Enter** save & new, **Esc** cancel; Tab works as usual. Calendars open only on click
  or Alt+Down, so typed dates are the fast path. Server errors land on their fields.
- `JsonImportDrawer`: Copy / Download template, scope "this tab" or "all masters", paste box, **Check** (dry run with a
  per-row result table) and **Import**, enabled only for exactly the text that passed the check.
- `workspaceRoutes.ts`: 16 Masters tabs (registry tabs flagged `registry`); `#registers/chg-7` now opens the CHG-7
  register as its own page inside the workspace instead of being the Charges tab.

### Folio numbering (PR-066 item 4)

A `folio_numbering` master (Capital Records group, one record per company): folio prefix, next folio number and
digits (`F02/` + 1 + 3 digits gives `F02/001`). The subscribers' allotment reads it, lets the user change it before
generating, and saves it with the next number after the folios it allotted. The same allotment advances
`certificate_numbering.next_distinctive_number` for the class (or creates a record for the class), so
`certificate_numbering` is no longer unread. Both writes go through `plan_changes` / `apply_plan` and are audited as
`COMPANY_MASTER_RECORD_*` via `subscribers_allotment`.

## Tests

- `backend/tests/test_company_masters.py` (17): normalisation, field errors and unknown keys, cross-field rules and
  computed amounts, CRUD with audit, 422 field errors, uniques and record limits, permissions, tenant isolation and
  entity kind, template blank row and current records, edited-template round trip, all-or-nothing import, duplicates
  inside one import, replace mode and `_delete`, committee references and rename follow-through, malformed payloads.
- `frontend/src/features/company-masters/masterForm.test.ts` (7) and the updated `workspaceRoutes.test.ts`.
- Browser check (2026-10-09): real frontend against a throwaway SQLite API. Keyboard entry, required errors, duplicate
  error on the field, JSON check blocking a bad row, import, committee + member via the reference select, every
  registry tab renders.

## Not done / next

- JSON import for the masters with their own tables (company profile, directors, shareholders, share classes,
  certificates) needs adapters onto their services.
- Firm-level masters seen in ComplyRelax: PCS firm master with letterhead, firm-wide RTA and debenture-holder lists,
  MIS reports (company summary, director tenure).
- Fetch from MCA (company by CIN, signatories, index of charges) and imports from MCA forms (MGT-7, DIR-12, ADT-1,
  SPICe+).
- The CHG-7 register is not yet generated from the `charges` master; DIR-8 / MBP-1 generation and the section 165
  directorship-limit check are not built.
- Letterhead customisation and meeting renumbering on the company master.
