# MCA forms catalogue

This document is an orientation catalogue of the MCA e-forms PracROC targets in its first releases: for each form, its purpose, the event or period that triggers it, the typical time limit, the governing provision and the typical signatories. It then explains how a form is represented in the PR-017 form engine (definition, version, fields, attachment rules, signatory rules, instance) and what the `form-definitions/` folder holds today. It is for engineers who need to recognise a form code in a workspace, a compliance rule or a filing record and know what it is for.

> Statutory references are for orientation. Due dates, fees, thresholds and form versions change; the authoritative values must be held in versioned compliance rules and form definitions and verified against current MCA notifications.

---

## 1. Reading the catalogue

- **Trigger** is what makes the form due: a period end (annual forms) or an event (event forms).
- **Typical time limit** is the statutory period as commonly applied; MCA frequently extends dates by circular and the rules change, so the operative value must come from `compliance_rules` (`due_offset_days`, `due_date_basis`), never from this page or from code.
- **Signatory** is the usual pattern; the exact rule depends on the company class and is held per form version in `mca_form_signatory_rules`.
- Late filing of most forms below attracts additional fees (Companies Act section 403 and the fee rules; LLP Act section 69); some forms, such as DIR-3 KYC, carry their own late fee instead.

## 2. Company forms — annual

| Form | Purpose | Trigger | Typical time limit | Provision | Typical signatory / certification |
|---|---|---|---|---|---|
| AOC-4 | Filing of financial statements, board's report, auditor's report | Financial year end and AGM | 30 days from the AGM (or from the last date by which the AGM should have been held) | s.137; Companies (Accounts) Rules 2014 | Director + CFO / CS / manager as applicable; certified by a practising CA / CS / CMA (exemptions by class) |
| AOC-4 XBRL | Same, in XBRL instance form for prescribed classes (listed companies and their Indian subsidiaries, paid-up capital or turnover above thresholds, Ind AS filers); variants AOC-4 CFS and AOC-4 NBFC exist | As AOC-4 | As AOC-4 | s.137; Companies (Filing of Documents and Forms in XBRL) Rules 2015 | As AOC-4; XBRL instance validated with the MCA tool; see [../xbrl/filing-workflow.md](../xbrl/filing-workflow.md) |
| MGT-7 | Annual return (shareholding, directors, meetings, indebtedness, remuneration) | Financial year end and AGM | 60 days from the AGM | s.92; Companies (Management and Administration) Rules 2014 | Director + CS (or PCS where no CS); MGT-8 certification by a PCS for listed companies and companies above prescribed capital / turnover |
| MGT-7A | Abridged annual return for OPCs and small companies (from FY 2020-21) | As MGT-7 | As MGT-7 | s.92 and rule 11 as amended | Director (OPC) or director + CS / PCS |
| DIR-3 KYC / DIR-3 KYC-WEB | Periodic KYC of every DIN holder | The KYC period fixed in rule 12A (long annual; amended more than once) | By the date fixed in rule 12A (historically 30 September; verify the current rule) | Rule 12A, Companies (Appointment and Qualification of Directors) Rules 2014 | The DIN holder; certified by a practising professional (e-form variant) |
| DPT-3 | Return of deposits and of money received that is not treated as deposits | Each financial year (as at 31 March) | By 30 June | s.73; rule 16, Companies (Acceptance of Deposits) Rules 2014 | Director; auditor's certificate attached where deposits are held |

## 3. Company forms — event based

| Form | Purpose | Trigger | Typical time limit | Provision | Typical signatory / certification |
|---|---|---|---|---|---|
| MGT-14 | Filing of resolutions and agreements with the ROC | Passing of a special resolution or a prescribed board resolution | 30 days from the resolution | s.117, s.179(3) | Director / CS; certified by a practising professional |
| DIR-12 | Appointment, cessation or change in designation of directors and KMP | Board / general meeting resolution, resignation, vacation | 30 days from the event | s.170(2), s.168; rules 15 and 18, Companies (Appointment and Qualification of Directors) Rules 2014 | Director / CS / manager; attachments DIR-2, DIR-8, resolution, resignation letter; certified by a practising professional |
| INC-22 | Notice of situation or change of registered office | Incorporation, shift within the city, or shift under s.12(5) / s.13 | 30 days from the change | s.12(4); rule 25 and the following rules, Companies (Incorporation) Rules 2014 | Director / CS; proof of address, NOC, utility bill; certified by a practising professional |
| PAS-3 | Return of allotment of shares (rights, private placement, bonus, conversion) | Allotment by the board | 30 days from allotment (15 days for private placement) | s.39(4), s.42(9); rule 12 and rule 14 of the PAS Rules 2014 | Director / CS; list of allottees, resolution, valuation report where applicable; certified by a practising professional |
| SH-7 | Notice of alteration of share capital (increase of authorised capital, consolidation, sub-division, redemption) | Shareholder resolution | 30 days from the resolution | s.64; rule 15, Companies (Share Capital and Debentures) Rules 2014 | Director / CS; altered MOA and resolution |
| ADT-1 | Notice of appointment of auditor | Appointment at the AGM or in a casual vacancy | 15 days from the meeting | s.139(1); rule 4, Companies (Audit and Auditors) Rules 2014 | Director / CS; auditor's consent and eligibility certificate, resolution |
| ADT-3 | Notice of resignation by auditor | Auditor's resignation | 30 days from resignation | s.140(2); rule 8 | The resigning auditor files this one |
| CHG-1 | Creation or modification of a charge (other than debentures) | Execution of the charge instrument | 30 days; later within the extended periods on additional / ad valorem fees | s.77, s.78, s.79; Companies (Registration of Charges) Rules 2014 | Company (director / CS) and the charge holder both sign; instrument attached; certified by a practising professional |
| CHG-4 | Satisfaction of a charge | Repayment / release | 30 days from satisfaction; later only within the further period the proviso to s.82(1) allows, on additional fees | s.82 | Company and charge holder; letter of satisfaction attached |

## 4. LLP forms

| Form | Purpose | Trigger | Typical time limit | Provision | Typical signatory / certification |
|---|---|---|---|---|---|
| Form 3 | Information about the LLP agreement and changes to it | Incorporation; any change to the agreement | 30 days from incorporation / change | s.23, LLP Act 2008; rule 21, LLP Rules 2009 | Designated partner; certified by a practising professional |
| Form 4 | Appointment, cessation or change in particulars of partners / designated partners | The change | 30 days | s.25(2); rule 22 | Designated partner; consent of incoming partner; certified by a practising professional |
| Form 8 | Statement of Account and Solvency | Financial year end | Within 30 days of the end of six months after FY end (30 October) | s.34(2), (3); rule 24 | Two designated partners; auditor where audit applies; certified by a practising professional |
| Form 11 | Annual Return of the LLP | Financial year end | Within 60 days of FY end (30 May) | s.35; rule 25 | Designated partner; PCS certification above prescribed contribution / turnover |

The LLP additional-fee scheme was revised in 2022; treat the current per-form amounts as fee configuration to verify, not as fixed values. See [../llp/forms.md](../llp/forms.md).

## 5. How PracROC models this

### Form engine (PR-017)

Migration `0017_mca_form_engine.py` (extended by `0052_mca_filing_dsc_ext.py`), models `backend/app/models/mca_form_*.py`, router `backend/app/api/v1/mca_forms.py`, schemas `backend/app/schemas/mca_forms.py`.

```text
mca_form_definitions (form_code, form_name, module, filing_type, is_active)
   └── mca_form_versions (version_code, effective_from, effective_to, is_current, schema_json, applicability_json)
          ├── mca_form_fields (field_key, label, field_type, section, sort_order, required, validation_json, binding_path)
          ├── mca_form_attachment_rules (attachment_code, name, required, condition_json)
          ├── mca_form_signatory_rules (role_code, signatory_type, certification_required, professional_type, rule_json)
          ├── form_validation_rules → validation_rules (PR-018)
          └── mca_form_instances (entity_id, financial_year_id, compliance_item_id, instance_reference, status, data_json)
                 └── mca_form_instance_attachments (attachment_rule_id, file_name, document_reference, status, uploaded_at)
```

All tables are tenant-scoped (`tenant_id` FK to `tenants` with `ondelete="CASCADE"`); `mca_form_instances.form_version_id` uses `ondelete="RESTRICT"` so a version with instances cannot be deleted, which preserves historical form versions (platform rule 9). A definition's `form_code`, `module` and `filing_type` are uppercased on create; `form_code` is indexed but not unique per tenant.

Endpoints (prefix `/api/v1`; writes on definitions, versions, fields, attachment and signatory rules require membership role `owner`, `admin` or `superuser`; instance and instance-attachment writes require only tenant membership):

```text
GET/POST /mca/forms                          GET filters: module, is_active
GET      /mca/forms/{form_id}
GET/POST /mca/forms/{form_id}/versions       POST with is_current=true clears is_current on earlier versions
GET      /mca/form-versions                  flattened version + definition (current_only)
GET      /mca/form-versions/{version_id}
GET/POST /mca/form-versions/{version_id}/fields
GET/POST /mca/form-versions/{version_id}/attachments
GET/POST /mca/form-versions/{version_id}/signatories
GET/POST /mca/form-instances                 GET filters: entity_id, status
GET/PATCH /mca/form-instances/{instance_id}
GET/POST /mca/form-instances/{instance_id}/attachments
POST     /mca/form-instances/{instance_id}/validate   (router validation.py)
```

A form instance is the draft of one form for one entity (and optionally one financial year and one compliance item). `status` defaults to `DRAFT` and is uppercased free text. `FormPreparationPage.tsx` sets `READY` only when every required field is filled, every required attachment rule has a linked document, a validation run exists and no blocking result is open (a client-side check; the API accepts any status), and it locks editing when the status is `FILED` or `SUBMITTED`. The validate endpoint checks required fields only (see [attachments.md](attachments.md) and [../architecture/form-engine.md](../architecture/form-engine.md)).

### Where the form codes appear elsewhere

| Place | Column | Notes |
|---|---|---|
| Compliance rules | `compliance_rules.form_code`, `compliance_items.form_code` | Links a rule or item to the form it produces |
| Annual filing workspace | `annual_filing_workspaces.aoc4_status`, `mgt7_status`, `mgt7a_status`, `xbrl_status` | Per-form status columns, defaults `NOT_STARTED` / `NOT_APPLICABLE` |
| Event filing workspace | `event_filing_workspaces.form_code` | Free text, uppercased |
| LLP compliance workspace | `llp_compliance_workspaces.form8_status`, `form8_due_date`, `form11_status`, `form11_due_date` | Form 8 / Form 11 tracked explicitly |
| Filing register | `filing_register.form_code`, `form_name`, `filing_category` | Uppercased free text; tests use `filing_category` `ANNUAL` and `EVENT` |
| Director appointments | `director_kmp_appointments.related_form`, `related_srn` | For example `DIR-12` |
| Office history | `company_office_history.related_form`, `related_srn` | For example `INC-22` |
| DSC usage | `dsc_usage_logs.form_code`, `srn` | Which form a DSC signed |

### `form-definitions/` folder

The repository folder `form-definitions/` is the intended home of seed definitions outside the database. Today it contains `company/{ADT-1, AOC-4, CHG-1, DIR-12, DPT-3, INC-22, MGT-14, MGT-7, MGT-7A, PAS-3}/definition.json` and `llp/{FORM-3, FORM-4, FORM-8, FORM-11}/definition.json`, each `definition.json` an empty `{}`. Each form folder has a README describing the form and its intended mapping, and the root `README.md` documents the folder layout, the target tables and a proposed (Planned) `definition.json` structure. There are no folders for AOC-4 XBRL, DIR-3 KYC, SH-7, ADT-3 or CHG-4. `backend/scripts/import_forms.py` is a placeholder (a comment and `sys.path` setup), and nothing reads this folder. Definitions therefore exist only if a tenant administrator creates them through the API.

Frontend: `#mca/forms` → `FormLibraryPage` (wired; lists form versions and instances with `listMcaFormVersions()` / `listMcaFormInstances()` and creates a draft with `createMcaFormInstance()`), `#mca/form-instances/<uuid>` → `FormPreparationPage` (wired; renders fields from the version's `mca_form_fields`, saves `data_json`, runs validation and links documents to attachment rules), `#mca/form-instances/<uuid>/validation` → `FormValidationSummaryPage`. Mock screen: `specs/mockscreens/06-mca-roc/6.5 mca-form-preparation-dir-12.png`.

Tests (not executed in this review): `backend/tests/test_mca_form_models.py`; `test_mca_slice_endpoints.py::test_instance_attachment_must_use_a_rule_of_the_instance_form_version`.

## 6. Gaps

1. No seeded catalogue: every `definition.json` is empty, the import script is a stub, and no JSON schema for a definition file has been agreed; the engine is a container without content.
2. No fee rules: the master plan lists "fee rules" under PR-017, but no table or JSON convention exists for normal or additional fees.
3. `applicability_json` is stored but never evaluated; which companies must file MGT-7A, AOC-4 XBRL or DPT-3 cannot be derived by code.
4. `form_code` is not unique per tenant, so duplicates of the same form can be created.
5. No pre-fill and no server-side rendering: `binding_path` is unused by any code path; the frontend renders generic inputs by `field_type`, and the API stores `data_json` as opaque JSON.
6. Instance status values (`DRAFT`, `READY`, anything else) are not constrained by the API; the `READY` gate and the `FILED` / `SUBMITTED` lock live only in `FormPreparationPage`, and there is no server-side transition guard between validation, maker-checker review and filing-record creation.

## Related

- [attachments.md](attachments.md), [filing-status.md](filing-status.md), [srn.md](srn.md), [mca-v3.md](mca-v3.md), [director-master.md](director-master.md)
- [../roc/annual-filing.md](../roc/annual-filing.md), [../roc/event-based-filing.md](../roc/event-based-filing.md), [../llp/forms.md](../llp/forms.md), [../xbrl/filing-workflow.md](../xbrl/filing-workflow.md), [../architecture/form-engine.md](../architecture/form-engine.md), [../database/form-model.md](../database/form-model.md)
- Specs: [PR-017-mca-form-engine](../../specs/PR-017-mca-form-engine/README.md), [PR-018-validation-engine](../../specs/PR-018-validation-engine/README.md), [PR-014-compliance-engine](../../specs/PR-014-compliance-engine/README.md), [PR-019-annual-filing](../../specs/PR-019-annual-filing/README.md), [PR-020-event-filing](../../specs/PR-020-event-filing/README.md), [PR-029-llp-compliance](../../specs/PR-029-llp-compliance/README.md), [PR-030-xbrl](../../specs/PR-030-xbrl/README.md)

_Last reviewed: 2026-10-03 (static review of the working tree)._
