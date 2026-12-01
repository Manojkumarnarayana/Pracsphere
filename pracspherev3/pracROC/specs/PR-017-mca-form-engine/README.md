# PR-017-mca-form-engine — README.md

## Overview

**PR-017 — MCA Form Definition Engine** is the layer that describes MCA / ROC e-forms as data instead of code. The master plan calls it "one of PracROC's most critical modules" and asks for configurable form metadata, form versions, effective dates, fields, attachments, signatories, certification, applicability and fee rules. Every later filing batch (validation, annual filing, event filing, filing register, AI form checker) is meant to read the shape of a form from here, so that no MCA form logic is hard-coded into a UI component and a change notified by MCA becomes a new form version rather than a code release.

What exists is the storage model, a CRUD API for it and three wired screens. Seven tenant-scoped tables (six from the original batch and `mca_form_instance_attachments`, added on 2026-10-03), one router with 19 routes, a Form Library that lists current form versions and creates draft instances, a Form Preparation screen that draws the fields, attachment checklist and signatory rules of the instance's form version generically by `field_type` and `section`, and an MCA / ROC Dashboard are built. There is no backend form engine: nothing loads a definition from `form-definitions/`, nothing maps entity master data into a draft through `binding_path`, nothing evaluates applicability or attachment conditions, nothing selects a version by effective date and there are no fee rules. The files under `backend/app/forms/` are one-line placeholders, every `form-definitions/**/definition.json` is an empty `{}`, and `backend/scripts/import_forms.py` contains only a comment. A draft instance stores its payload in a text column; the Form Preparation screen and the required-field check in the PR-018 router (`validate_form_instance` in `backend/app/api/v1/validation.py`) both read it as a JSON object keyed by `field_key`. The backend itself never parses it.

This module was being extended while this review was written: new routes, a new table, a new migration, a merge revision and rewritten pages appeared on 2026-10-03. The documents in this folder describe the working tree as read at the end of the review; re-check the router and the pages before relying on a route count or a screen description.

---

## Specification ID

```text
PR-017
```

Module code used in requirement IDs: `MFE`.

---

## Status

Status values: `Built` (present in the working tree), `Partial` (present but incomplete against this spec), `Planned` (not present).

| Area | Status | Evidence |
|---|---|---|
| Form definition, version, field, attachment-rule, signatory-rule and instance models | Built | `backend/app/models/mca_form_definition.py`, `mca_form_version.py`, `mca_form_field.py`, `mca_form_attachment_rule.py`, `mca_form_signatory_rule.py`, `mca_form_instance.py` |
| Instance attachment records (append-only, one row per recorded document) | Partial | `backend/app/models/mca_form_instance_attachment.py`; `list_instance_attachments`, `create_instance_attachment` in `mca_forms.py`. A row holds a file name and a free-text `document_reference`; no file is uploaded or stored |
| Migrations | Built | `backend/migrations/versions/0017_mca_form_engine.py` (six tables), `0052_mca_filing_dsc_ext.py` (`mca_form_instance_attachments`, plus filing and DSC objects owned by other batches) |
| Single migration head | Built | Nine `0052_*` revisions revise `0051_release_acceptance`; `backend/migrations/versions/0053_mockscreen_merge.py` merges all nine (empty `upgrade()` / `downgrade()`) |
| Pydantic schemas | Built | `backend/app/schemas/mca_forms.py` |
| Router (19 routes) registered under `/api/v1` | Built | `backend/app/api/v1/mca_forms.py`, `backend/app/api/router.py` |
| Tenant scoping of every query | Built | Every `select` in `mca_forms.py` filters on `tenant_id == context.tenant.id` |
| Versioning (version code, effective dates, single current version per form) | Partial | `create_version` clears `is_current` on older versions; no uniqueness, no effective-date validation, no "version in force on a date" lookup, versions are not immutable |
| Validation that parent and linked records belong to the tenant | Partial | `create_version` checks its parent form; `create_instance` checks the form version and the entity; `create_instance_attachment` checks the instance and that the rule belongs to the form version of that instance. `create_field`, `create_attachment_rule` and `create_signatory_rule` do not check `version_id`; `create_instance` does not check `financial_year_id` or `compliance_item_id` |
| Admin-only maintenance of definitions | Built | Local `require_admin` on the five definition-side `POST` routes |
| Authorization on draft instances | Partial | `POST` / `PATCH /mca/form-instances` and `POST /mca/form-instances/{instance_id}/attachments` need tenant membership only; no permission code |
| Certification rules | Partial | `certification_required` and `professional_type` columns on `mca_form_signatory_rules`; stored only |
| Applicability | Partial | `applicability_json` text column on the version; never parsed or evaluated |
| Fee rules | Planned | No table, column, schema or route |
| Definition loader / importer from `form-definitions/` | Planned | `backend/app/forms/loader.py` and `backend/scripts/import_forms.py` are placeholders; all 14 `definition.json` files are `{}` |
| Form engine (render model, prefill mapping, attachment and signatory resolution) | Partial | Prefill mapping built (`backend/app/forms/mapping.py`, `POST /mca/form-instances/{id}/prefill` and `/prefill/apply`, history table `mca_form_instance_field_history`); render model, attachment and signatory resolution still planned. `engine.py`, `attachments.py`, `signatories.py` are still placeholders; `validators.py` is the PR-018 engine. The only rendering is client-side in `FormPreparationPage.tsx` (fields by `field_type`, grouped by `section`) |
| Update / deactivate / delete for definitions, versions, fields and rules | Planned | No `PATCH` / `DELETE` route except `PATCH /mca/form-instances/{instance_id}` |
| Instance status lifecycle and history | Planned | `status` is free text defaulting to `DRAFT`; no history table; no audit write. Only attachment records carry an actor (`uploaded_by_user_id`) |
| Pagination on list routes | Planned | Lists return every matching row (flagged by the PR-057 audit) |
| Form Library screen | Partial | `frontend/src/pages/mca/FormLibraryPage.tsx` — wired; lists current versions (`listMcaFormVersions({ current_only: true })`) with search and a module filter, lists instances, a "Prepare" modal creates a draft (`createMcaFormInstance`) and opens it, "Record Filed Form" (PR-021) records a form already filed on the portal as a FILED instance, and Form Instances rows show the filing status and can be archived. No definition detail view, no filing-type or active filter, no definition administration |
| Form Preparation screen | Partial | `frontend/src/pages/mca/FormPreparationPage.tsx` — wired; renders fields generically, saves `data_json`, links PR-013 documents as attachment records, shows signatory rules, runs PR-018 validation and offers "Mark Ready to File" (sets status `READY`). No Preview, no Send for Review, no signatory selection, no due date |
| MCA / ROC Dashboard screen | Partial | `frontend/src/pages/mca/McaRocDashboardPage.tsx` — wired; stat cards, charts and a filing tracker from filing-register, compliance and form-instance data. Filters Financial Year, Form Type and Owner and the "Prepare AOC-4 / MGT-7 / DIR-12", "Check SRN" and "Import MCA Data" actions of the prompt are absent |
| Frontend API client | Partial | `frontend/src/api/mcaForms.ts` — 13 typed functions covering definitions, versions, fields, rules, instances and attachment records; the module's pages call 11 of them (all except `listMcaForms`, used only by `SettingsOverviewPage`, and `listMcaFormValidationRules`); no definition-side write function |
| Backend tests | Partial | `backend/tests/test_mca_form_models.py` (4 model-construction tests); one direct-call test of `create_instance_attachment` in `backend/tests/test_mca_slice_endpoints.py`; no HTTP-level API test |
| Archive of form instances | Built | `POST /api/v1/mca/form-instances/{instance_id}/archive` (admin; also archives the instance's live filing rows); `GET /mca/form-instances` hides archived rows unless `include_archived=true`; migration `0056_recorded_filings` (2026-10-03) |
| Recorded (already filed) forms | Built | PR-021 `POST /api/v1/filings/record` creates an instance in status `FILED` with the SRN as `instance_reference`, or converts an unfiled draft of the same form with that reference |
| Frontend tests | Planned | None for this module |

---

## Scope

- MCA form definitions per tenant: form code, name, owning module, filing type, description, active flag.
- Form versions: version code, effective-from and effective-to dates, schema document, applicability document, current-version flag.
- Field definitions per version: key, label, type, section, order, required flag, validation document, binding path to master data.
- Attachment rules per version: attachment code, name, required flag, condition document.
- Signatory and certification rules per version: role code, signatory type, certification flag, certifying professional type, rule document.
- Fee rules per version (in the master plan; not built).
- Draft form instances linked to a form version, an entity and optionally a financial year and a compliance item, holding the draft payload, a status and notes.
- Attachment records per instance, each tied to one attachment rule of the form version.
- Tenant-scoped APIs for all of the above.
- Form Library and Form Preparation screens, and the MCA / ROC landing dashboard.
- A loader that imports the repository `form-definitions/` tree into versioned records.
- Migration, tests and documentation.

---

## Out of Scope

- Validation rules, validation runs and readiness status — [PR-018](../PR-018-validation-engine/README.md).
- Annual filing and event filing workspaces — [PR-019](../PR-019-annual-filing/README.md), [PR-020](../PR-020-event-filing/README.md).
- Filing register, SRN, challan and acknowledgement — [PR-021](../PR-021-filing-register/README.md), [PR-022](../PR-022-srn-challan-ack/README.md).
- Digital signature certificates and the act of signing — [PR-023](../PR-023-dsc/README.md).
- Maker-checker review tasks — [PR-016](../PR-016-workflow-tasks/README.md).
- Submission to, or data exchange with, the MCA portal — [PR-033](../PR-033-mca-integration/README.md).
- AI-assisted form checking — [PR-042](../PR-042-ai-form-checker/README.md).
- XBRL instance documents — [PR-030](../PR-030-xbrl/README.md).
- Generation of the MCA e-form file itself (PDF or web-form payload). No batch in the working tree produces one.

---

## Dependencies

Upstream (this batch builds on):

| Batch | What PR-017 uses |
|---|---|
| [PR-001-foundation](../PR-001-foundation/README.md) | App factory, router registration, error body, `Base` / `TimestampMixin` |
| [PR-002-authentication](../PR-002-authentication/README.md) | `get_current_user` (Bearer JWT); `users` table (`mca_form_instance_attachments.uploaded_by_user_id`) |
| [PR-003-tenancy](../PR-003-tenancy/README.md) | `get_tenant_context`, `TenantContext`; `tenants` table |
| [PR-006-entity-master](../PR-006-entity-master/README.md) | `entities` table and `Entity` model (`mca_form_instances.entity_id`; looked up in `create_instance`) |
| [PR-012-financial-year](../PR-012-financial-year/README.md) | `entity_financial_years` table (`mca_form_instances.financial_year_id`) |
| [PR-014-compliance-engine](../PR-014-compliance-engine/README.md) | `compliance_items` table (`mca_form_instances.compliance_item_id`) |
| [PR-016-workflow-tasks](../PR-016-workflow-tasks/README.md) | Migration predecessor `0016_workflow_tasks` |

Downstream (rely on this batch):

| Batch | Relationship |
|---|---|
| [PR-018-validation-engine](../PR-018-validation-engine/README.md) | `0018_validation_engine` revises `0017_mca_form_engine`; its migration references `mca_form_versions.id` and `mca_form_instances.id`; `backend/app/api/v1/validation.py` looks up `McaFormInstance` before creating a validation run, and its `validate_form_instance` reads the `mca_form_fields` rows of the instance version to report required fields missing from `data_json` |
| [PR-021-filing-register](../PR-021-filing-register/README.md) | `0021_filing_register` adds `form_instance_id → mca_form_instances.id` (`SET NULL`); `backend/app/api/v1/filings.py` checks the instance belongs to the tenant and the entity |
| [PR-019-annual-filing](../PR-019-annual-filing/README.md), [PR-020-event-filing](../PR-020-event-filing/README.md) | Target: workspaces open a draft instance per form. As built, no model of those batches has a foreign key to a PR-017 table; `event_filing_workspaces.form_code` is an unlinked string |
| [PR-014-compliance-engine](../PR-014-compliance-engine/README.md) | Target: `compliance_rules.form_code` and `compliance_items.form_code` resolve to a form definition. As built they are unlinked strings |
| [PR-042-ai-form-checker](../PR-042-ai-form-checker/README.md) | Target: checks run against a form version. As built `ai_form_check_jobs.form_code` is an unlinked string |
| Main dashboard and command palette | "New Filing" in `frontend/src/pages/dashboard/DashboardPage.tsx` and in `frontend/src/components/command-palette/CommandPalette.tsx` navigates to `#mca/forms` |

---

## As-Built Implementation Map

| Layer | Path |
|---|---|
| Models | `backend/app/models/mca_form_definition.py`, `mca_form_version.py`, `mca_form_field.py`, `mca_form_attachment_rule.py`, `mca_form_signatory_rule.py`, `mca_form_instance.py`, `mca_form_instance_attachment.py` |
| Model registration | `backend/app/models/__init__.py` |
| Legacy scaffold models (placeholders, unused) | `backend/app/models/form_definition.py`, `backend/app/models/form_submission.py` |
| Migrations | `backend/migrations/versions/0017_mca_form_engine.py`, `backend/migrations/versions/0052_mca_filing_dsc_ext.py`; merge revision `backend/migrations/versions/0053_mockscreen_merge.py` |
| Schemas | `backend/app/schemas/mca_forms.py` |
| Router | `backend/app/api/v1/mca_forms.py` (registered in `backend/app/api/router.py`) |
| Unregistered scaffold router (placeholder) | `backend/app/api/v1/forms.py` |
| Service packages (empty) | `backend/app/services/forms/`, `backend/app/services/filings/` (`.gitkeep` and an empty `__init__.py` each) |
| Engine package (placeholders) | `backend/app/forms/__init__.py`, `engine.py`, `loader.py`, `mapping.py`, `attachments.py`, `signatories.py`, `validators.py`, `definitions/` |
| Import script (placeholder) | `backend/scripts/import_forms.py` |
| Definition files (empty `{}`) | `form-definitions/company/{AOC-4,CHG-1,DPT-3,MGT-7,MGT-7A,PAS-3}/definition.json`, `form-definitions/llp/{FORM-3,FORM-4,FORM-8,FORM-11}/definition.json` |
| Seeded definition files (version `2026.1`, `PENDING_PROFESSIONAL_REVIEW`) | `form-definitions/company/{RUN,DIR-3,DIR-12,INC-22,INC-24,INC-32,INC-33,INC-34,INC-35,INC-9,INC-20A,ADT-1,MGT-14}/definition.json` |
| Frontend pages | `frontend/src/pages/mca/FormLibraryPage.tsx`, `FormPreparationPage.tsx`, `McaRocDashboardPage.tsx` |
| Frontend API client | `frontend/src/api/mcaForms.ts` |
| Routes | `frontend/src/App.tsx` — `#mca`, `#mca/forms`, `#mca/form-instances/<id>` (`#mca/form-instances/<id>/validation` belongs to PR-018) |
| Sidebar | `frontend/src/app/navigation.ts` — group `mca` ("MCA / ROC") |
| Tests | `backend/tests/test_mca_form_models.py`; `backend/tests/test_mca_slice_endpoints.py` (one test for this router) |
| Generator script | `scripts/P017.ps1` |

---

## Known Gaps

1. **Form engine: prefill from company records built (2026-10-31); no render model.** `backend/app/forms/mapping.py` resolves each field's `binding_path` through the binding catalogue shared with the pracSI fill-data API (`backend/app/services/fill_data/bindings.py CATALOGUE`, not duplicated) against the instance's company, its current registered office, the linked (or given) filing and an optional director appointed in the company. `POST /api/v1/mca/form-instances/{instance_id}/prefill` (body `director_id`, `filing_id`, both optional) returns, per bound field, the current draft value, the proposed value and a status (`PROPOSED` empty in draft, `SAME`, `HAS_VALUE` differs, `UNRESOLVED` with a reason such as `director_not_selected`, `filing_not_linked`, `no_registered_office`, `empty_in_records`, `unknown_binding`); it writes nothing. `POST …/prefill/apply` (adds `field_keys`, `overwrite`) re-reads the values server-side, writes the chosen ones into `data_json`, never replaces a value already in the draft unless `overwrite` is true, refuses FILED / SUBMITTED / archived instances (409), and records one `mca_form_instance_field_history` row per change (migration `0080_form_engine`; personal identifiers are stored as `value_redacted` with no value) plus a `MCA_FORM_PREFILL_APPLIED` security audit event (keys and sources only). `GET …/field-history` lists the rows. Values are shown to the signed-in user in clear (no vault tokenisation; that is for data leaving PracROC). Same permission as `PATCH` of the instance (tenant membership). The Form Preparation screen's "Fill from company records" action shows proposed vs current values with checkboxes (fields empty in the draft are ticked; typed values are never preselected) and a director picker; the earlier silent client-side fill of `entities.*` fields on page load was removed. Still not built: a backend render model, attachment / signatory resolution, applicability, history rows for ordinary `PATCH` edits.
2. **No definitions and no loader.** All 14 `form-definitions/**/definition.json` files are `{}`; `backend/app/forms/loader.py` and `backend/scripts/import_forms.py` are placeholders. A new tenant has an empty Form Library until an administrator posts definitions by hand.
3. **Versioning is advisory.** There is no unique constraint on `(tenant_id, form_code)` or `(form_definition_id, version_code)`, no check that `effective_from <= effective_to`, no overlap check, no lookup of the version in force on a given date, and no rule that a version already used by an instance cannot change. Fields and rules can be added to a version at any time.
4. **Parent and cross-tenant references are only partly validated.** `create_field`, `create_attachment_rule` and `create_signatory_rule` do not check that `version_id` exists in the tenant of the caller. `create_instance` checks the form version and the entity but not `financial_year_id` or `compliance_item_id`, and does not check that the financial year or compliance item belongs to the chosen entity. A row can carry one tenant in `tenant_id` and point at a record of another tenant.
5. **Fee rules are missing entirely**, although the master plan lists them.
6. **JSON documents are opaque text.** `schema_json`, `applicability_json`, `validation_json`, `condition_json`, `rule_json` and `data_json` are `Text` columns that accept any string; this module never parses, validates or evaluates them. (`validate_form_instance` in the PR-018 router parses `data_json` and treats malformed JSON as an empty object; the Form Preparation page does the same and also reads `validation_json.options` for select fields.)
7. **Instance lifecycle is free text.** `status` accepts any string up to 40 characters; any tenant member can set it; there is no transition rule, no history and no audit record of who changed a draft. The Form Preparation "Mark Ready to File" button sends `status: "READY"` through the same unrestricted `PATCH`, so readiness is a client-side judgement with no maker-checker.
8. **Definitions cannot be corrected.** There is no update, deactivate or delete route for definitions, versions, fields or rules.
9. **Attachments are records, not files.** `mca_form_instance_attachments` stores a file name and a free-text `document_reference`. The Form Preparation screen fills `document_reference` with the id of a PR-013 document chosen from `listDocuments`, but the column is not a foreign key and the server does not verify it. The required-attachment count on the screen is computed in the browser; no server-side check exists.
10. **The UI prepares a form only partly.** The Form Preparation screen renders fields, saves the draft, links documents and runs validation, but has no Preview, no Send for Review, no signatory selection, no prefill and no due date; the Form Library has no definition detail or administration; the MCA / ROC Dashboard lacks several filters and actions of its prompt (see [FRONTEND.md](FRONTEND.md) section 12). The UI hard-codes a few instance status values (`READY`, `FILED`, `SUBMITTED`, and the filed / review sets on the dashboard) that no backend rule defines.
11. **Model and migration disagree on two indexes.** `McaFormInstance` declares `index=True` on `financial_year_id` and `compliance_item_id`; the migration does not create them (reported by the PR-055 audit as `INDEX_COVERAGE`, low).
12. **No pagination** on any list route (PR-057 audit: `UNBOUNDED_QUERY` and `PAGINATION`, medium).
13. **Tests cover model construction only.** No HTTP-level API, tenant-isolation, authorization or frontend test exists for this module; apart from one direct-call test of `create_instance_attachment`, the routes, model, migration and pages changed on 2026-10-03 have no test.
14. **The migration chain is branched before the merge.** `0052_mca_filing_dsc_ext` and eight other `0052_*` revisions all declare `down_revision = "0051_release_acceptance"`; `0053_mockscreen_merge` joins them into one head. Downgrading below `0053` re-opens nine branches; to remove only `0052_mca_filing_dsc_ext`, name the target revision explicitly instead of using `downgrade -1`.

---

## Mock Screens

| Screen | Image | Prompt | Implemented by |
|---|---|---|---|
| MCA Form Preparation (DIR-12) | `specs/mockscreens/06-mca-roc/6.5 mca-form-preparation-dir-12.png` | `specs/mockscreens/prompts/06-mca-roc/mca-form-preparation-dir-12.md` | `FormPreparationPage.tsx` (partial: generic fields, summary cards, progress steps, document checklist, signatories, validation; no Preview, Send for Review or due date) |
| MCA / ROC Dashboard | `specs/mockscreens/06-mca-roc/6.6 mca-roc-dashboard.png` | `specs/mockscreens/prompts/06-mca-roc/mca-roc-dashboard.md` | `McaRocDashboardPage.tsx` (partial: cards, charts, tracker; some filters and actions missing) |

There is no mock screen or prompt for the Form Library; `FormLibraryPage.tsx` was generated by `scripts/P017.ps1` without one. The other images in `specs/mockscreens/06-mca-roc/` (6.1 to 6.4, 6.7, 6.8) belong to the filing, register, SRN and AI form checker batches.

---

## Document Index

| File | Contents |
|---|---|
| [README.md](README.md) | This overview, status, implementation map and known gaps |
| [SPEC.md](SPEC.md) | Domain model, versioning rules, architecture, platform-rule compliance, definition of done |
| [REQUIREMENTS.md](REQUIREMENTS.md) | Numbered `REQ-MFE-*` requirements with status and evidence |
| [ACCEPTANCE.md](ACCEPTANCE.md) | Acceptance criteria, verification commands, sign-off table |
| [API.md](API.md) | The 19 routes as built, request and response fields, errors, planned endpoints |
| [DATABASE.md](DATABASE.md) | The seven tables, keys, indexes, integrity gaps |
| [FRONTEND.md](FRONTEND.md) | Routes, sidebar, the three screens, gaps against the mock screens |
| [BACKEND.md](BACKEND.md) | Module layout, handlers, rules enforced, planned engine components |
| [SECURITY.md](SECURITY.md) | Tenant isolation, authorization matrix, threats, security gaps |
| [TESTING.md](TESTING.md) | Test inventory, coverage gaps, required tests, commands |
| [MIGRATION.md](MIGRATION.md) | Revisions `0017_mca_form_engine` and `0052_mca_filing_dsc_ext`, objects created, downgrade, safety notes |
| [CHECKLIST.md](CHECKLIST.md) | Implementation checklist with statically verified items ticked |
| [BATCH_STATUS.md](BATCH_STATUS.md) | Generator marker written by `scripts/P017.ps1` |

---

## Related Documentation

- [docs/architecture/form-engine.md](../../docs/architecture/form-engine.md) — form-engine architecture.
- [docs/database/form-model.md](../../docs/database/form-model.md) — form data model.
- [docs/mca/forms.md](../../docs/mca/forms.md), [docs/mca/attachments.md](../../docs/mca/attachments.md), [docs/mca/mca-v3.md](../../docs/mca/mca-v3.md) — MCA forms, attachments and the V3 portal.
- [docs/testing/form-regression.md](../../docs/testing/form-regression.md) — form regression testing.
- [docs/audits/pr055-database-integrity.md](../../docs/audits/pr055-database-integrity.md), [docs/audits/pr057-performance-query-hardening.md](../../docs/audits/pr057-performance-query-hardening.md) — audit reports with findings that name this module.
- [DESIGN.md](../../DESIGN.md) — design system for the screens.
- [SECURITY.md](../../SECURITY.md) — platform security behaviour and known gaps.
- `PracROC Project Structure and Implementation Batches.md` (repository root) — section "PR-017 — MCA Form Definition Engine".
