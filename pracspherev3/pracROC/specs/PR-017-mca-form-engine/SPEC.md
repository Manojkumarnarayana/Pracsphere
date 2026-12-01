# PR-017-mca-form-engine — SPEC.md

## 1. Specification

| Field | Value |
|---|---|
| ID | PR-017 |
| Name | MCA Form Definition Engine |
| Product | PracROC |
| Status | Partial — storage model, CRUD API, attachment records and three wired screens (including a client-side generic field renderer) built; loader, backend engine, prefill, fee rules and version governance planned |
| Priority | Critical (the master plan names it one of the most critical modules; every filing batch depends on it) |
| Type | Feature batch (backend + database + frontend + repository form definitions) |
| Dependencies | PR-001, PR-002, PR-003, PR-006, PR-012, PR-014, PR-016 |
| Module code | `MFE` |

---

## 2. Purpose

PracROC form preparation must be metadata driven rather than hard-coded. MCA revises e-forms, attachments, signatory requirements and fees by notification; a product that encodes a form in a React component or a Python function has to be re-released for each change and loses the ability to explain how a past filing was prepared.

This batch must therefore hold every MCA / ROC form as a **versioned definition** — metadata, fields, attachment requirements, signatory and certification requirements, applicability and fee rules, each bound to an effective period — and let a user open a **draft instance** of one version for one entity. It is the "Form preparation" stage of the core platform flow:

```text
Entity master → Event / Financial year → Compliance rule engine → Checklist
   → Document collection → Form preparation (PR-017) → Validation (PR-018)
   → Maker-checker review (PR-016) → MCA filing → SRN / challan / acknowledgement
```

Validation and filing submission are separate later batches.

---

## 3. Objectives

1. Represent a form definition (code, name, module, filing type) independently of its versions.
2. Represent each version with a version code, an effective period, a schema document and applicability metadata, and keep superseded versions permanently.
3. Represent fields, attachment rules and signatory / certification rules as rows owned by one version.
4. Represent fee rules per version so that a fee estimate is derived from data, not code.
5. Let a user create and save a draft instance for a tenant, entity, optional financial year, optional compliance item and a selected form version.
6. Import the repository `form-definitions/` tree into those records with provenance.
7. Give the frontend a single render model so that screens draw any form from its definition.
8. Keep all of it tenant isolated, authorised and auditable.

Objectives 1, 3 and 5 are met at storage level, and objective 5 also in the UI (create from the Form Library, save from Form Preparation). Objective 2 is partly met. Objective 7 is partly met: `FormPreparationPage.tsx` draws any version from its field rows, but there is no server-side render model. Objectives 4 and 6 are not met. Objective 8 is partly met (isolation on reads and on most writes; see [SECURITY.md](SECURITY.md)).

---

## 4. Scope

### 4.1 In scope

- Tables, models, schemas and API for definitions, versions, fields, attachment rules, signatory rules, instances and instance attachment records.
- Version governance: uniqueness, effective-date rules, current-version selection, immutability once used.
- Fee rules.
- Loader and import script for `form-definitions/`.
- Engine services: render model, master-data binding, attachment and signatory resolution.
- Form Library, Form Preparation and MCA / ROC Dashboard screens.

### 4.2 Out of scope

- Validation rules and runs (PR-018), filing workspaces (PR-019, PR-020), filing register and SRN (PR-021, PR-022), DSC (PR-023), MCA portal integration (PR-033), AI form checking (PR-042), XBRL (PR-030).
- Producing the MCA e-form file or submitting it.

---

## 5. Domain model and business rules

### 5.1 Concepts as built

| Concept | Table | Meaning |
|---|---|---|
| Form definition | `mca_form_definitions` | One MCA / ROC form known to a tenant, e.g. `AOC-4`. Holds `form_code`, `form_name`, `module`, `filing_type`, `description`, `is_active` |
| Form version | `mca_form_versions` | One revision of a definition: `version_code`, `effective_from`, `effective_to`, `schema_json`, `applicability_json`, `is_current` |
| Field | `mca_form_fields` | One input of a version: `field_key`, `label`, `field_type`, `section`, `sort_order`, `required`, `validation_json`, `binding_path` |
| Attachment rule | `mca_form_attachment_rules` | One attachment a version expects: `attachment_code`, `name`, `required`, `condition_json` |
| Signatory rule | `mca_form_signatory_rules` | One signing or certifying party a version expects: `role_code`, `signatory_type`, `certification_required`, `professional_type`, `rule_json` |
| Form instance | `mca_form_instances` | One draft of one version for one entity: `form_version_id`, `entity_id`, optional `financial_year_id` and `compliance_item_id`, `instance_reference`, `status`, `data_json`, `notes` |
| Instance attachment record | `mca_form_instance_attachments` | One document recorded against one attachment rule of the form version of an instance: `attachment_rule_id`, `file_name`, `document_reference`, `status`, `uploaded_at`, `uploaded_by_user_id`, `notes`. Append-only; added on 2026-10-03 |

Definitions are stored **per tenant** (`tenant_id` on every table). There is no platform-wide catalogue shared by all tenants.

### 5.2 Value sets as built

No enum, check constraint or constant list exists for any of these columns. The router upper-cases some of them and stores whatever it receives.

| Column | Normalisation in `mca_forms.py` | Values seen in source |
|---|---|---|
| `mca_form_definitions.form_code` | upper-cased | `AOC-4` (test) |
| `mca_form_definitions.module` | upper-cased | `ANNUAL_FILING` (test) |
| `mca_form_definitions.filing_type` | upper-cased | `ANNUAL` (test) |
| `mca_form_versions.version_code` | stored as sent | `2026.1` (test) |
| `mca_form_fields.field_type` | upper-cased | `TEXT` (test) |
| `mca_form_attachment_rules.attachment_code` | upper-cased | none |
| `mca_form_signatory_rules.role_code`, `signatory_type`, `professional_type` | upper-cased | none |
| `mca_form_instances.status` | upper-cased | default `DRAFT`; the UI sends `READY` ("Mark Ready to File" in `FormPreparationPage.tsx`) and treats `FILED` and `SUBMITTED` as locked / filed; `McaRocDashboardPage.tsx` also counts `APPROVED`, `REGISTERED` and `COMPLETED` as filed. None of these is defined by a backend rule |
| `mca_form_instance_attachments.status` | upper-cased | default `UPLOADED` |

### 5.3 Versioning as built

- A version belongs to exactly one definition (`form_definition_id`, `ON DELETE CASCADE`).
- `create_version` verifies the parent form belongs to the tenant, then, when the payload has `is_current = true` (the default), sets `is_current = false` on every other current version of that form before inserting the new row. This is the only versioning rule in code.
- `effective_from` and `effective_to` are nullable dates stored without any check.
- `list_versions` returns versions newest first by `created_at`.
- An instance references a version with `ON DELETE RESTRICT`, so a version that has instances cannot be deleted at database level. Deleting the parent definition cascades to its versions and would be blocked by the same restriction. No route deletes either.
- Fields, attachment rules and signatory rules reference their version with `ON DELETE CASCADE`.
- `GET /mca/form-versions` (optionally `current_only=true`) and `GET /mca/form-versions/{version_id}` return a version together with the code, name, module and filing type of its definition. They do not select a version by date.
- `create_instance` accepts any version of the tenant: it does not require the version to be current, in force on a reference date, or to belong to an active definition.

### 5.4 Versioning rules required (target, not yet implemented)

1. `form_code` is unique within a tenant; `version_code` is unique within a definition.
2. `effective_from` is mandatory for a published version and `effective_to`, when present, is not earlier than `effective_from`.
3. Effective periods of the versions of one form do not overlap; the version in force on a date is the one whose period contains that date. `is_current` is derived from that rule or kept consistent with it.
4. A version has a lifecycle (proposed values `DRAFT`, `PUBLISHED`, `RETIRED`). Fields and rules may change only while it is `DRAFT`. Once an instance exists for a version, the version and its children are immutable; a change means a new version.
5. An instance is created against the version in force on its reference date (financial-year end or event date) unless a user with authority selects another and the reason is recorded.
6. Superseded versions are never deleted (platform rule 9).

### 5.5 Instance lifecycle

As built: `status` defaults to `DRAFT`; `PATCH /mca/form-instances/{instance_id}` lets any tenant member set any value. The Form Preparation screen enables "Mark Ready to File" only when its own browser-side checks pass (required fields filled, required attachment rules recorded, a validation run with no open blocking result, no unsaved changes) and then sends `status: "READY"`; the server repeats none of those checks. The PR-018 route `POST /mca/form-instances/{instance_id}/validate` computes a readiness status (`READY` / `NOT_READY`) on a validation run from the required fields of the version, but does not change the status of the instance.

Target (proposed, to be aligned with the mock screen statuses "Draft, Validation Error, Review Required, Ready to File"):

```text
DRAFT → VALIDATION_ERROR ⇄ DRAFT
DRAFT → REVIEW_REQUIRED → READY_TO_FILE → FILED
            └────────── returned ──────────┘
```

Transitions to `REVIEW_REQUIRED` and `READY_TO_FILE` must depend on a validation run (PR-018) and a maker-checker approval (PR-016); the payload becomes read-only at `READY_TO_FILE`.

### 5.6 Draft payload and attachments as built

- `data_json` is a string. This module stores and returns it without interpretation. `validate_form_instance` in `backend/app/api/v1/validation.py` reads it as a JSON object whose keys are the `field_key` values of the version; malformed JSON or a non-object value is treated as empty. That is the only definition of the payload shape in the code.
- An attachment record ties an instance to one attachment rule of the same form version (the router rejects a rule of another version with 400). It stores a file name and a free-text `document_reference`; no file is uploaded. The Form Preparation screen puts the id of a PR-013 document in `document_reference`, but the server does not verify it. Only the browser compares the recorded attachments with the rules marked `required`, and nothing evaluates `condition_json`.
- Signatory rules are stored only. No record links an instance to an actual signatory, professional or DSC.

### 5.7 Statutory orientation

The repository reserves a definition folder for these forms. The descriptions are for orientation only; form numbers, applicability, attachments, signatories and fees change by MCA notification, and the authoritative content must be held in the versioned definitions and re-verified against current MCA notifications before use.

| Folder | Form (commonly understood purpose) |
|---|---|
| `form-definitions/company/AOC-4` | Filing of financial statements (Companies Act 2013, section 137) |
| `form-definitions/company/MGT-7`, `MGT-7A` | Annual return (section 92); MGT-7A is the abridged return for one person companies and small companies |
| `form-definitions/company/ADT-1` | Notice of appointment of auditor (section 139) |
| `form-definitions/company/DIR-12` | Particulars of appointment of, and changes among, directors and key managerial personnel (section 170) |
| `form-definitions/company/INC-22` | Notice of situation or change of registered office (section 12) |
| `form-definitions/company/MGT-14` | Filing of resolutions and agreements (section 117) |
| `form-definitions/company/PAS-3` | Return of allotment (section 39) |
| `form-definitions/company/CHG-1` | Creation or modification of charge (section 77) |
| `form-definitions/company/DPT-3` | Return of deposits (Companies (Acceptance of Deposits) Rules 2014) |
| `form-definitions/llp/FORM-3`, `FORM-4` | LLP agreement particulars; appointment and changes of partners / designated partners (LLP Act 2008) |
| `form-definitions/llp/FORM-8`, `FORM-11` | Statement of account and solvency; annual return of an LLP |

---

## 6. Architecture and flow

### 6.1 As built

```text
React pages (pages/mca/*)           wired; call 11 of the 13 client functions; FieldInput renders by field_type
   │  frontend/src/api/mcaForms.ts  (reads for definitions, versions, fields, rules,
   │                                 instances, attachment records; instance create / update)
   ▼
FastAPI router  backend/app/api/v1/mca_forms.py   (19 routes)
   │  Depends(get_tenant_context)  → tenant + membership role
   │  require_admin(context)       → definition-side POST only
   ▼
SQLAlchemy models  mca_form_*      (direct session use; no service, no repository)
   ▼
PostgreSQL  seven mca_form_* tables  (migrations 0017_mca_form_engine, 0052_mca_filing_dsc_ext)

backend/app/api/v1/validation.py (PR-018)
   └─ validate_form_instance reads mca_form_fields.required + instance data_json

form-definitions/**/definition.json   {}   ── not read by anything
backend/app/forms/*.py                comments only
backend/scripts/import_forms.py       comment only
```

### 6.2 Target (not yet implemented)

```text
form-definitions/<family>/<FORM>/definition.json   (versioned, reviewed in git)
        │  loader + import script (idempotent, records provenance)
        ▼
definition → version → fields / attachment rules / signatory rules / fee rules
        │
        ▼  forms.engine.build_render_model(version)
render model  ──────────────►  generic form renderer in the UI (no per-form component)
        │
        ▼  forms.mapping.prefill(instance)   binding_path → entity / director / FY data
draft instance (data_json)  ──► validation (PR-018) ──► review (PR-016) ──► filing (PR-019/020/021)
```

---

## 7. Data model summary

Seven tables, all with `id` (UUID primary key), `tenant_id` (FK `tenants.id`, `CASCADE`, indexed), `created_at`, `updated_at`.

```text
mca_form_definitions 1 ──< mca_form_versions 1 ──< mca_form_fields
                                             1 ──< mca_form_attachment_rules
                                             1 ──< mca_form_signatory_rules
                                             1 ──< mca_form_instances >── entities
                                                                      >── entity_financial_years (optional)
                                                                      >── compliance_items (optional)
mca_form_instances 1 ──< mca_form_instance_attachments >── mca_form_attachment_rules
                                                       >── users (uploaded_by_user_id, optional)
```

No unique constraint and no check constraint exists on any of the seven tables. Column detail is in [DATABASE.md](DATABASE.md).

---

## 8. API summary

Nineteen routes under `/api/v1`, all requiring `Authorization: Bearer` and `X-Tenant-ID`:

- Definitions: `GET /mca/forms`, `POST /mca/forms`, `GET /mca/forms/{form_id}`.
- Versions: `GET` and `POST /mca/forms/{form_id}/versions`; `GET /mca/form-versions`, `GET /mca/form-versions/{version_id}` (version with its definition metadata).
- Fields, attachment rules, signatory rules: `GET` and `POST /mca/form-versions/{version_id}/fields`, `/attachments`, `/signatories`.
- Instances: `GET` and `POST /mca/form-instances`, `GET` and `PATCH /mca/form-instances/{instance_id}`.
- Instance attachment records: `GET` and `POST /mca/form-instances/{instance_id}/attachments`.

There is no update or delete for definition-side resources, no fee-rule route, no import route and no render-model route. Detail is in [API.md](API.md).

---

## 9. Frontend summary

| Hash | Page | State |
|---|---|---|
| `#mca` | `McaRocDashboardPage` | Wired; filing, compliance and form-instance summary |
| `#mca/forms` | `FormLibraryPage` | Wired; current versions, instances, "Prepare" creates a draft, "Record Filed Form" records a filed form (PR-021), instances can be archived |
| `#mca/form-instances/<id>` | `FormPreparationPage` | Wired; generic field rendering, draft save, attachment records, validation, "Mark Ready to File" |

No screen creates or edits a definition, a version, a field or a rule. Detail is in [FRONTEND.md](FRONTEND.md).

---

## 10. Platform-rule compliance

| Rule | Position of this batch |
|---|---|
| 1. No MCA form logic hard-coded in UI; versioned form definitions | **Partly met.** The data model for versioned definitions exists, `FormPreparationPage.tsx` renders fields from `mca_form_fields` by `field_type` with no form-code branch, and the only server-side interpretation of a draft (the PR-018 required-field check) is driven by `mca_form_fields`. The rule is not demonstrated end to end because no form definition has content, and the UI hard-codes a few instance status values |
| 2. Configurable, versioned compliance rules | Not applicable here, except fee rules, which must be data and are not built |
| 3. Tenant isolation | **Partly met.** Every table has an indexed `tenant_id` and every query filters on it. Instance creation validates the form version and the entity, and attachment records validate the instance and the rule; field, attachment-rule and signatory-rule creation do not validate `version_id`, and instance creation does not validate the financial year or the compliance item |
| 4. Audit sensitive mutations | **Not met.** No audit write and no history table; `created_by` / `updated_by` are not stored on definitions, versions or instances. Only attachment records store who recorded them |
| 5. Human review of AI-derived data | Not applicable as built. Target: a prefilled or AI-suggested value in a draft carries its source and is confirmed by a person before filing |
| 6. Never overwrite filing evidence | **Partly met.** Attachment records are append-only by convention (no update or delete route). `PATCH` still overwrites `data_json` in place with no version history, and a version used by a filed instance can still gain or lose meaning because its children are mutable |
| 7. Schema change through migrations | **Met.** `0017_mca_form_engine` creates six tables and `0052_mca_filing_dsc_ext` creates `mca_form_instance_attachments` |
| 8. Integration adapters; no coupling to MCA portal HTML | Met by absence: nothing in this batch touches the portal |
| 9. Preserve historical form versions; store provenance | **Partly met.** Old versions are kept (no delete route; `RESTRICT` from instances). Immutability is not enforced and there is no provenance column (source notification, import file, checksum) |
| 10. Maker-checker for critical workflows | **Not met.** Publishing a version requires no second person, and "Mark Ready to File" lets the preparer set `READY` directly |
| 11. Acceptance checklist must pass | Not accepted — see [ACCEPTANCE.md](ACCEPTANCE.md) |

---

## 11. Non-functional requirements

| Area | Requirement | As built |
|---|---|---|
| Performance | List routes are paginated and bounded; a render model for one version is served in one request | No pagination; a client needs four requests to assemble one version (version detail, fields, attachment rules, signatory rules) |
| Integrity | Uniqueness and effective-date rules are enforced by the database as well as the API | No unique or check constraint |
| Payload size | `data_json` and the definition documents have a documented size limit | `Text` columns with no limit in schema or router |
| Typing | JSON documents are stored as `JSONB` and validated against a schema | `Text`, unvalidated |
| Reproducibility | A past instance can always be re-rendered exactly as prepared | Not guaranteed; versions are mutable |
| Observability | Definition changes and instance status changes are logged with actor and request ID | Access log only (platform middleware) |
| Accessibility | Screens follow `DESIGN.md` and the shared `ui` primitives | All three pages use the shared primitives; field inputs carry `aria-label`s. Not checked in a browser |

---

## 12. Risks and open questions

1. **Catalogue ownership.** Definitions are tenant rows. MCA forms are the same for every firm, so each tenant must be seeded separately and will drift. Decide whether to add a platform catalogue (rows without a tenant, read-only to tenants) with tenant-level overrides, or to keep per-tenant copies created by the importer.
2. **Schema document versus field rows.** `schema_json` on the version and the `mca_form_fields` rows can both describe the fields. One must be the source of truth; the other derived or removed.
3. **Expression language.** `applicability_json`, `condition_json`, `validation_json` and `rule_json` need one documented grammar shared with PR-014 and PR-018.
4. **Binding paths.** `binding_path` has no defined syntax or resolver; the master-data shape it points into (entity, company master, directors, shareholders, auditors, financial year) must be specified.
5. **Fees.** MCA fees depend on factors such as authorised capital, form type and delay. They must be modelled as versioned data with an effective period and never as constants in code.
6. **Mutable history.** Until version immutability exists, an instance cannot prove which fields and rules it was prepared against.
7. **Scaffold duplicates.** `backend/app/models/form_definition.py`, `form_submission.py` and `backend/app/api/v1/forms.py` are empty scaffolds with names close to the real files; they invite code in the wrong place.

---

## 13. Definition of done

- [ ] All requirements in [REQUIREMENTS.md](REQUIREMENTS.md) are `Built`.
- [ ] Uniqueness, effective-date and immutability rules are enforced in the database and the API.
- [ ] Fee rules are modelled, versioned and exposed.
- [ ] The loader imports every folder under `form-definitions/` and at least the annual-filing and director-change forms have reviewed, non-empty definitions.
- [ ] The Form Preparation screen renders fields, attachments and signatories from the definition, saves a draft and contains no form-specific branch.
- [ ] Parent and cross-tenant references are validated on every write.
- [ ] Attachment records reference stored documents and required attachments are checked before an instance can be marked ready.
- [ ] Definition changes and instance status changes are audited with the acting user.
- [ ] API, tenant-isolation, authorization and frontend tests exist and have been run.
- [ ] Migration applies and downgrades on a clean database.
- [ ] [ACCEPTANCE.md](ACCEPTANCE.md) is signed off.
