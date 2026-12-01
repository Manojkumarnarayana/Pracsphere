# PR-017-mca-form-engine — BACKEND.md

## 1. Purpose

This document describes the backend of the MCA Form Definition Engine as it exists in `backend/app` — models, schemas, every router handler and the rules they enforce — and the engine components the target specification requires that are not yet built. It is a static description of the source; nothing was run.

The router, schemas and one model were changed on the review date (2026-10-03). This document describes the files as last read; items added that day are marked "added 2026-10-03".

---

## 2. Module layout

```text
backend/
├── app/
│   ├── api/
│   │   ├── router.py                         includes mca_forms_router under settings.api_prefix
│   │   └── v1/
│   │       ├── mca_forms.py                  BUILT  — 19 routes, 3 helpers
│   │       └── forms.py                      placeholder (comment only, not registered)
│   ├── models/
│   │   ├── mca_form_definition.py            BUILT  — McaFormDefinition
│   │   ├── mca_form_version.py               BUILT  — McaFormVersion
│   │   ├── mca_form_field.py                 BUILT  — McaFormField
│   │   ├── mca_form_attachment_rule.py       BUILT  — McaFormAttachmentRule
│   │   ├── mca_form_signatory_rule.py        BUILT  — McaFormSignatoryRule
│   │   ├── mca_form_instance.py              BUILT  — McaFormInstance
│   │   ├── mca_form_instance_attachment.py   BUILT  — McaFormInstanceAttachment (added 2026-10-03)
│   │   ├── form_definition.py                placeholder (legacy scaffold)
│   │   └── form_submission.py                placeholder (legacy scaffold)
│   ├── schemas/
│   │   └── mca_forms.py                      BUILT  — 16 Pydantic models
│   ├── services/
│   │   └── forms/                            empty package (.gitkeep, empty __init__.py)
│   └── forms/
│       ├── __init__.py                       empty
│       ├── engine.py                         placeholder ("# forms engine")
│       ├── loader.py                         placeholder ("# forms loader")
│       ├── mapping.py                        placeholder ("# forms mapping")
│       ├── attachments.py                    placeholder ("# forms attachments")
│       ├── signatories.py                    placeholder ("# forms signatories")
│       ├── validators.py                     placeholder ("# forms validators")
│       └── definitions/                      .gitkeep and an empty __init__.py
├── migrations/versions/
│   ├── 0017_mca_form_engine.py               BUILT  — six tables
│   └── 0052_mca_filing_dsc_ext.py            BUILT  — mca_form_instance_attachments (+ filing / DSC objects of other batches)
├── scripts/import_forms.py                   placeholder (path setup and a comment)
└── tests/
    ├── test_mca_form_models.py               BUILT  — 4 tests
    └── forms/                                .gitkeep only
```

There is no service module, no repository module and no worker for this batch. Handlers use the SQLAlchemy session directly.

---

## 3. Models

All seven classes inherit `TimestampMixin` and `Base` from `backend/app/models/base.py` and are imported in `backend/app/models/__init__.py`. None declares a `relationship()`, a `__table_args__`, a unique constraint or a check constraint. Column detail is in [DATABASE.md](DATABASE.md).

| Class | Table | Parent references |
|---|---|---|
| `McaFormDefinition` | `mca_form_definitions` | `tenant_id` |
| `McaFormVersion` | `mca_form_versions` | `form_definition_id` (`CASCADE`) |
| `McaFormField` | `mca_form_fields` | `form_version_id` (`CASCADE`) |
| `McaFormAttachmentRule` | `mca_form_attachment_rules` | `form_version_id` (`CASCADE`) |
| `McaFormSignatoryRule` | `mca_form_signatory_rules` | `form_version_id` (`CASCADE`) |
| `McaFormInstance` | `mca_form_instances` | `form_version_id` (`RESTRICT`), `entity_id` (`CASCADE`), `financial_year_id` (`SET NULL`), `compliance_item_id` (`SET NULL`) |
| `McaFormInstanceAttachment` | `mca_form_instance_attachments` | `form_instance_id` (`CASCADE`), `attachment_rule_id` (`CASCADE`), `uploaded_by_user_id` (`SET NULL`) |

---

## 4. Schemas — `backend/app/schemas/mca_forms.py`

| Schema | Role | Notes |
|---|---|---|
| `FormDefinitionCreate` / `FormDefinitionRead` | Definition | `form_code` 2–80, `form_name` 2–240, `module` ≤ 80, `filing_type` ≤ 60; read adds `id` |
| `FormVersionCreate` / `FormVersionRead` | Version | `version_code` ≤ 40, optional dates, optional JSON strings, `is_current` default `True`; read adds `id`, `form_definition_id` |
| `FormVersionDetailRead` | Version with its definition | `FormVersionRead` plus `form_code`, `form_name`, `module`, `filing_type`, `description` (added 2026-10-03) |
| `FormFieldCreate` / `FormFieldRead` | Field | Read adds `id`, `form_version_id` |
| `AttachmentRuleCreate` / `AttachmentRuleRead` | Attachment rule | Read adds `id`, `form_version_id` |
| `SignatoryRuleCreate` / `SignatoryRuleRead` | Signatory rule | Read adds `id`, `form_version_id` |
| `FormInstanceCreate` / `FormInstanceRead` | Instance | `status` default `DRAFT`, ≤ 40; read adds `id` |
| `FormInstanceUpdate` | Instance patch | `status`, `data_json`, `notes`, all optional |
| `InstanceAttachmentCreate` / `InstanceAttachmentRead` | Attachment record | `attachment_rule_id`, `file_name` 1–240, `document_reference` ≤ 160, `status` default `UPLOADED`, `notes`; read adds `id`, `form_instance_id`, `uploaded_at`, `uploaded_by_user_id` (added 2026-10-03) |

Read schemas use `ConfigDict(from_attributes=True)` and inherit from the create schema, so they do not expose `tenant_id`, `created_at` or `updated_at`. There is no validator on any schema: dates are not compared, JSON strings are not parsed, and enumerated strings are not restricted.

---

## 5. Router — `backend/app/api/v1/mca_forms.py`

`router = APIRouter(tags=["mca-forms"])`. Every handler takes `db: Session = Depends(get_db)` and `context: TenantContext = Depends(get_tenant_context)`.

### 5.1 Helpers

| Function | Behaviour |
|---|---|
| `_version_detail(version, form)` | Builds a `FormVersionDetailRead` from a version row and its definition row |
| `get_instance_or_404(db, tenant_id, instance_id)` | Selects an instance by `id` and tenant; raises `404 Form instance not found`. Used by the two attachment-record handlers (`get_instance` and `update_instance` still inline the same query) |
| `require_admin(context)` | Raises `403 MCA form administration permission required` unless `context.membership_role` is `owner`, `admin` or `superuser` |

### 5.2 Handlers

| Handler | Route | What it does |
|---|---|---|
| `list_forms` | `GET /mca/forms` | Selects definitions of the tenant; optional exact filters `module`, `is_active`; orders by `form_code` |
| `create_form` | `POST /mca/forms` | `require_admin`; inserts a definition with `form_code`, `module`, `filing_type` upper-cased; commit, refresh, return |
| `get_form` | `GET /mca/forms/{form_id}` | Selects by `id` and tenant; 404 `Form not found` |
| `list_versions` | `GET /mca/forms/{form_id}/versions` | Selects versions by tenant and `form_definition_id`, newest `created_at` first; does not check the form exists |
| `create_version` | `POST /mca/forms/{form_id}/versions` | `require_admin`; loads the form in the tenant (404 if absent); if `payload.is_current`, sets `is_current = False` on every current version of the form; inserts the new version; one commit |
| `list_form_versions` | `GET /mca/form-versions` | Joins versions to definitions, both tenant-filtered; optional `current_only`; orders by `form_code`, then newest version first; returns `FormVersionDetailRead` rows (added 2026-10-03) |
| `get_form_version` | `GET /mca/form-versions/{version_id}` | Same join for one version; 404 `Form version not found` (added 2026-10-03) |
| `list_fields` | `GET /mca/form-versions/{version_id}/fields` | Selects by tenant and `form_version_id`, ordered by `sort_order` |
| `create_field` | `POST /mca/form-versions/{version_id}/fields` | `require_admin`; inserts with `field_type` upper-cased; does not load the version |
| `list_attachments` | `GET /mca/form-versions/{version_id}/attachments` | Selects attachment rules by tenant and `form_version_id`; no ordering |
| `create_attachment_rule` | `POST /mca/form-versions/{version_id}/attachments` | `require_admin`; inserts with `attachment_code` upper-cased; does not load the version |
| `list_signatories` | `GET /mca/form-versions/{version_id}/signatories` | Selects by tenant and `form_version_id`; no ordering |
| `create_signatory_rule` | `POST /mca/form-versions/{version_id}/signatories` | `require_admin`; inserts with `role_code`, `signatory_type` and (when present) `professional_type` upper-cased; does not load the version |
| `list_instances` | `GET /mca/form-instances` | Selects instances of the tenant; hides archived rows unless `include_archived=true`; optional exact filters `entity_id`, `status` (query alias of `instance_status`); newest first |
| `create_instance` | `POST /mca/form-instances` | No role check. Loads the form version in the tenant (`400 Invalid form version`) and the entity in the tenant (`400 Invalid entity`); inserts with `status` upper-cased. Does not load the financial year or compliance item |
| `get_instance` | `GET /mca/form-instances/{instance_id}` | Selects by `id` and tenant; 404 `Form instance not found` |
| `update_instance` | `PATCH /mca/form-instances/{instance_id}` | No role check; loads by `id` and tenant (404 if absent); applies only the fields present in the body via `model_dump(exclude_unset=True)`; upper-cases a non-empty `status`; commit, refresh, return |
| `list_instance_attachments` | `GET /mca/form-instances/{instance_id}/attachments` | `get_instance_or_404`; selects attachment records by tenant and instance, newest first (added 2026-10-03) |
| `create_instance_attachment` | `POST /mca/form-instances/{instance_id}/attachments` | No role check. `get_instance_or_404`; loads the attachment rule by `id`, tenant and the form version of the instance (`400 Invalid attachment rule for this form version`); inserts a record with `status` upper-cased, `uploaded_at = datetime.now(timezone.utc)` and `uploaded_by_user_id = context.user.id`. Append-only by convention (added 2026-10-03) |
| `archive_instance` | `POST /mca/form-instances/{instance_id}/archive` | `require_admin`; 409 if already archived; sets `archived_at`, `archived_by_user_id`, `archive_reason` and archives the instance's live filing rows through PR-021 `archive_filing_row` (history + audit event); one commit (added 2026-10-03) |

### 5.3 Related handler in another router

`backend/app/api/v1/validation.py` (PR-018) declares `POST /mca/form-instances/{instance_id}/validate` (`validate_form_instance`). It loads the instance, loads the `McaFormField` rows of its form version, parses `data_json` with `json.loads` (malformed or non-object JSON is treated as `{}`), and writes a validation run with one blocking `REQUIRED_FIELD_MISSING` result per required field whose `field_key` has no value. This is the only code in the repository that reads a field definition to judge a draft, and it fixes the convention that the payload is a JSON object keyed by `field_key`. Its docstring states that rule expressions are not evaluated because they have no agreed grammar.

---

## 6. Validation and business rules actually enforced

1. Tenant scoping on every `select` and on every insert (`tenant_id = context.tenant.id`).
2. Admin-only creation of definitions, versions, fields, attachment rules and signatory rules.
3. A version can be created only under a form of the same tenant.
4. Creating a current version demotes the other current versions of the same form.
5. An instance can be created only for a form version and an entity of the same tenant.
6. An attachment record can be created only for an instance of the tenant and an attachment rule of that instance's form version.
7. Upper-casing of code-like strings listed in section 5.2.
8. String length limits from the Pydantic schemas; UUID and date parsing by FastAPI.
9. Database foreign keys (existence of the referenced row in any tenant) and `NOT NULL` columns.

Not enforced anywhere in this router: uniqueness of codes, effective-date order or overlap, selection of the version in force, immutability of a version, membership of `version_id` in the tenant when creating fields and rules, membership of `financial_year_id` and `compliance_item_id` in the tenant or in the entity, allowed status values or transitions, JSON well-formedness, payload size, conformity of `data_json` to the fields of the version, completeness of required attachments.

---

## 7. Authorization as built

| Operation | Check |
|---|---|
| All reads | Tenant membership (`get_tenant_context`); superuser bypasses membership |
| Create definition, version, field, attachment rule, signatory rule | `require_admin` — role in `{owner, admin, superuser}` |
| Create instance, update instance, record an attachment | Tenant membership only |

The router does not use `backend/app/core/permissions.py:require_permission` or `backend/app/core/rbac.py:require_permission_code`, and `backend/scripts/seed_permissions.py` defines no permission code for forms. The PR-056 audit report lists `backend\app\api\v1\mca_forms.py` under an informational `AUTHORIZATION` finding ("Privileged membership-role bypass/guard present; confirm this is intentional").

---

## 8. History and audit recording as built

- Definitions, versions, fields, rules and instances: none. No history table, no audit record and no acting user; the only trace of a change is `updated_at`.
- Attachment records: `uploaded_by_user_id` and `uploaded_at` are set from the session, and earlier records are kept when a replacement is recorded. This is the only place in the module where an actor is stored.

`backend/app/audit/*` are placeholders, so there is no central audit service to call.

---

## 9. Error handling

Handlers raise `HTTPException` for 400, 403 and 404. Dependencies raise 400, 401, 403 and 404 (see [API.md](API.md) section 9). The handlers in `backend/app/core/exceptions.py` wrap all of these in the standard body. No handler in this router catches `sqlalchemy.exc.IntegrityError`; a foreign-key or `NOT NULL` violation at commit is left to the generic exception handler, which returns `500 Internal server error` without detail. There is no explicit `db.rollback()` in the router; the session is closed by `get_db`.

---

## 10. Performance notes

The committed PR-057 audit report (`docs/audits/pr057-performance-query-hardening.md`) names `backend\app\api\v1\mca_forms.py` in three findings: `UNBOUNDED_QUERY` (medium — list routes have `select()` without `.limit()`), `PAGINATION` (medium — several `GET` routes without pagination markers) and `QUERY_EXECUTION` (low — `db.execute=11`). The report predates the routes added on 2026-10-03, which add two more unbounded lists (`list_form_versions`, `list_instance_attachments`) and more `db.execute` calls. `backend/app/core/pagination.py` is a placeholder, so there is no shared pagination helper to adopt yet.

`list_instances` returns the full `data_json` of every instance of the tenant in one response.

---

## 11. Target design (not yet implemented)

All items below are `Planned`. Names are proposals unless the file already exists as a placeholder.

| Component | Location | Responsibility |
|---|---|---|
| Definition file format | `form-definitions/<family>/<FORM>/definition.json` | One document per form with metadata, versions (code, effective period, source notification), fields, attachment rules, signatory rules, applicability, fee rules. Described by a JSON schema |
| Loader | `backend/app/forms/loader.py` | Read and schema-validate definition files; upsert definition, version and children idempotently; record provenance; never alter a published version |
| Import script | `backend/scripts/import_forms.py` | Command-line entry for the loader, per tenant or for a platform catalogue |
| Engine | `backend/app/forms/engine.py` | Build the render model for a version; resolve the version in force on a date |
| Mapping | `backend/app/forms/mapping.py` | Resolve `binding_path` against entity, company / LLP master, directors, shareholders, auditors and financial year; return value plus source for each field |
| Attachments | `backend/app/forms/attachments.py` | Evaluate `condition_json` against the draft to decide which attachments are required; compare with the recorded attachment rows; link records to stored documents (PR-013) |
| Signatories | `backend/app/forms/signatories.py` | Evaluate `rule_json`; propose eligible signatories and certifying professionals (PR-009, PR-011) and check DSC availability (PR-023) |
| Validators | `backend/app/forms/validators.py` | Field-level checks from `validation_json`; shared with PR-018 |
| Fee rules | new model and migration | Versioned fee tables and a fee-estimate function |
| Service layer | `backend/app/services/forms/` | Version governance (uniqueness, effective dates, publish, immutability), cross-tenant reference validation, instance lifecycle, history and audit writes |
| Permissions | PR-047 catalogue | Proposed codes such as `mca_forms.read`, `mca_forms.manage`, `mca_forms.prepare`, `mca_forms.review` replacing `require_admin` |
| Pagination | `backend/app/core/pagination.py` | Shared limit / offset for all list routes |
| Integrity error mapping | router or service | Convert uniqueness and reference violations to 409 / 400 |

The engine must stay free of form-specific branches: behaviour that differs between forms belongs in the definition data.
