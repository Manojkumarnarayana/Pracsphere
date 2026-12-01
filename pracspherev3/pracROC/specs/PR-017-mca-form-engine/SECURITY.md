# PR-017-mca-form-engine — SECURITY.md

## 1. Purpose

This document records the security behaviour of the MCA Form Definition Engine as built, the controls the target specification requires, and the gaps between them. It is consistent with the root [SECURITY.md](../../SECURITY.md), which describes platform-wide authentication, tenancy and known gaps. Findings are from a static reading of `backend/app/api/v1/mca_forms.py`, its models and schemas, and the frontend pages; nothing was exercised.

Form definitions decide what a statutory filing contains, who signs it and which attachments it needs. A wrong or tampered definition produces wrong filings for every entity that uses it, so definition changes are compliance-relevant mutations in the sense of platform rule 4.

---

## 2. Authentication

Every route depends on `get_tenant_context`, which depends on `get_current_user` (`backend/app/api/deps.py`): a `Bearer` access token is required, decoded, and resolved to an active user. Failures return 401 (`Authentication required`, `Invalid access token`, `Invalid user`). There is no unauthenticated route in this module.

---

## 3. Tenant isolation

### 3.1 How queries are scoped

`get_tenant_context` (`backend/app/core/tenancy.py`) reads `X-Tenant-ID`, loads an active tenant and verifies the caller's membership (a superuser bypasses membership). Every `select` in the router includes `<Model>.tenant_id == context.tenant.id`, and every insert sets `tenant_id=context.tenant.id`. No schema accepts `tenant_id` from the client.

| Handler group | Scoping |
|---|---|
| `list_forms`, `get_form` | `McaFormDefinition.tenant_id` |
| `list_versions`, `create_version` | `McaFormVersion.tenant_id`; parent form looked up by `id` and tenant on create |
| `list_form_versions`, `get_form_version` | Join of version and definition with the tenant filter on both tables |
| `list_fields`, `list_attachments`, `list_signatories` | Child table `tenant_id` and `form_version_id` |
| `list_instances`, `get_instance`, `update_instance` | `McaFormInstance.tenant_id` |
| `list_instance_attachments`, `create_instance_attachment` | Instance loaded by `id` and tenant (`get_instance_or_404`); attachment rows filtered by `tenant_id` |

A record of another tenant addressed by identifier returns 404 (`get_form`, `create_version`, `get_form_version`, `get_instance`, `update_instance`, the attachment-record routes) or an empty list (child lists of a version).

### 3.2 Cross-tenant reference validation

| Write | Reference | Validated against the tenant? |
|---|---|---|
| `create_version` | `form_id` | Yes — 404 `Form not found` |
| `create_field` | `version_id` | **No** |
| `create_attachment_rule` | `version_id` | **No** |
| `create_signatory_rule` | `version_id` | **No** |
| `create_instance` | `form_version_id` | Yes — 400 `Invalid form version` |
| `create_instance` | `entity_id` | Yes — 400 `Invalid entity` |
| `create_instance` | `financial_year_id` | **No** |
| `create_instance` | `compliance_item_id` | **No** |
| `create_instance_attachment` | `instance_id` | Yes — 404 `Form instance not found` |
| `create_instance_attachment` | `attachment_rule_id` | Yes, and it must belong to the form version of the instance — 400 `Invalid attachment rule for this form version` |

Consequences of the unvalidated references, derived from the code path:

- An administrator of tenant A who knows a version UUID of tenant B can attach fields and rules to it. The rows carry tenant A in `tenant_id`, so tenant B does not see them through this API, but the database then holds rows that join two tenants.
- Any member of tenant A can create an instance whose `financial_year_id` or `compliance_item_id` belongs to tenant B, or to a different entity of tenant A. The insert succeeds when the identifier exists and fails when it does not, which is an existence oracle across tenants.
- Later batches partly compensate: `backend/app/api/v1/filings.py` accepts a `form_instance_id` only if the instance matches both the tenant and the entity of the filing.

Identifiers are random UUIDs, which makes guessing impractical but is not an access control.

---

## 4. Authorization matrix

| Action | As built | Target |
|---|---|---|
| List / read definitions, versions, fields, rules | Any tenant member | Permission `mca_forms.read` (proposed) |
| Create definition | `owner`, `admin`, `superuser` (`require_admin`) | `mca_forms.manage` (proposed) |
| Create version | `owner`, `admin`, `superuser` | `mca_forms.manage`; publishing needs a second approver |
| Create field / attachment rule / signatory rule | `owner`, `admin`, `superuser` | `mca_forms.manage`, and only while the version is a draft |
| Update / retire definition or version | Not available | `mca_forms.manage` |
| List / read instances and attachment records | Any tenant member | `mca_forms.read`, optionally narrowed to assigned entities or clients |
| Create instance | Any tenant member | `mca_forms.prepare` (proposed) |
| Update instance payload and notes | Any tenant member | `mca_forms.prepare`; blocked once ready to file |
| Set instance status | Any tenant member, any value | Controlled transitions; "ready to file" needs `mca_forms.review` held by a user other than the preparer |
| Record an attachment against an instance | Any tenant member | `mca_forms.prepare` |
| Archive an instance (and its filing rows) | `owner`, `admin`, `superuser` | `mca_forms.manage` |
| Record a form already filed on the portal (PR-021 `POST /filings/record`) | `owner`, `admin`, `superuser` | `filings.record` |
| Import definitions from the repository | Not available | Platform administrator |

The router uses a local role set, not the permission system of PR-004 (`core/permissions.py`) or PR-047 (`core/rbac.py`). No permission code for this module exists in `backend/scripts/seed_permissions.py`. The proposed codes above are not present anywhere in the code.

---

## 5. Sensitive data and PII

- Definition-side tables hold no personal data.
- `mca_form_instances.data_json` and `notes` will hold whatever a form needs: for the forms planned in `form-definitions/` that includes director names, DIN, PAN, addresses, shareholding and financial figures. The column is plain `TEXT`, returned in full by every instance read, including the list route, to any tenant member.
- `mca_form_instance_attachments` holds file names, a free-text document reference, notes and the identifier of the user who recorded the attachment. It holds no file content.
- No field-level masking, no encryption beyond what the database and transport provide, and no size limit exist.
- The Form Preparation screen puts payload values into antd input components and prints labels, rule names and file names as React text content, which is escaped and not interpreted as markup.

Target: restrict instance reads by permission, exclude `data_json` from list responses, mask identifiers such as PAN in list and summary views, and document retention for drafts that never become filings.

---

## 6. Audit requirements

As built:

- Definitions, versions, fields, rules and instances: no audit record, no history table and no actor column.
- Attachment records: `uploaded_by_user_id` and `uploaded_at` are set by the server from the session, never from the request body, and earlier records are retained.

Required:

1. Definition, version, field and rule creation or change — actor, time, request ID, before and after values.
2. Version publication and retirement — actor and approver.
3. Instance creation, each payload save and each status change — actor, time, and the previous payload retained.
4. Import runs — source file, checksum, importer, counts of created and unchanged records.

These depend on the central audit capability of [PR-048](../PR-048-audit-security/README.md); `backend/app/audit/*` are placeholders today.

---

## 7. Input validation

| Input | As built | Gap |
|---|---|---|
| Path and body UUIDs, dates, booleans, integers | Parsed by FastAPI / Pydantic; 422 on failure | — |
| Code and label strings | `max_length` in the schemas; `min_length=2` on `form_code` and `form_name`, `min_length=1` on `file_name` | Empty strings accepted for other required strings; no character whitelist for codes |
| `description`, `notes` | Unbounded strings | Size limit |
| `schema_json`, `applicability_json`, `validation_json`, `condition_json`, `rule_json`, `data_json` | Any string, unbounded | Must be parsed as JSON, schema-validated and size-limited |
| `status` (instance and attachment record) | Any string ≤ 40, upper-cased | Enumerated set and transition rules |
| `module`, `filing_type`, `field_type`, `signatory_type`, `professional_type` | Any string, upper-cased | Enumerated sets |
| `file_name`, `document_reference` | Free text with length limits | `file_name` must be treated as a label only and never used to build a storage path |
| Query filters `status`, `module` | Bound parameters in SQLAlchemy `select` | None for injection; values are compared without normalisation |

All database access uses SQLAlchemy expressions with bound parameters; no SQL is built by string concatenation in this router.

---

## 8. Module-specific rules

1. **Definitions are data, not code.** No form-specific logic may live in a UI component or in the engine. Behaviour that differs between forms must come from the stored definition.
2. **Rule documents are not code.** `applicability_json`, `condition_json`, `validation_json` and `rule_json` must be evaluated by a restricted interpreter over a documented grammar. They must never be passed to `eval`, a template engine or a SQL fragment. As built they are not evaluated at all.
3. **Historical versions are preserved.** A version that an instance or a filing refers to must never be edited or deleted. As built, deletion is blocked by `ON DELETE RESTRICT` only; edits through child `POST` routes are not blocked.
4. **Filing evidence is not overwritten.** Once an instance backs a filing, its payload and attachments are evidence. As built, attachment records are append-only by convention, but `PATCH` overwrites `data_json` at any time and in any status, and an attachment record points at a free-text reference rather than an immutable stored document.
5. **Human review of derived data.** Values prefilled from master data, from MCA downloads or from AI extraction must be marked with their source and confirmed by a person before the instance can be marked ready. Not built (there is no prefill).
6. **Maker-checker.** Publishing a version and marking an instance ready to file must require a second person. Not built: the Form Preparation "Mark Ready to File" button lets the preparer send `status: "READY"` directly, gated only by checks that run in the browser.
7. **Statutory accuracy.** A definition imported from `form-definitions/` must carry the reference of the MCA notification it reflects and the name of the reviewer who verified it; fees, attachments and signatory rules change and must be re-verified before use.

---

## 9. Threats and mitigations

| Threat | As built | Mitigation required |
|---|---|---|
| Member of another tenant reads definitions or drafts | Mitigated: membership check and `tenant_id` filter on every read | Two-tenant tests to prove it |
| Cross-tenant reference planted in a field, rule or instance | Partly mitigated (section 3.2) | Look up every referenced row with the tenant filter before insert |
| Ordinary member marks a draft ready, or rewrites a reviewed payload | Not mitigated; the UI exposes "Mark Ready to File" to every member and its readiness checks are client-side only, so a direct `PATCH` bypasses them | Permission codes, server-side transition rules, self-approval block, payload freeze |
| Administrator silently changes a version that past filings used | Not mitigated | Version lifecycle and immutability; audit trail |
| Duplicate or contradictory definitions cause the wrong form version to be used | Not mitigated | Unique constraints, effective-date validation, deterministic version resolution |
| Attachment recorded for a document that does not exist | Not mitigated: `document_reference` is unverified text (the UI fills it with a PR-013 document id, but a direct request can send anything) | Foreign key to a stored document with checksum (PR-013) |
| Oversized JSON string exhausts memory or storage | Not mitigated | Request-size and field-size limits |
| Unbounded list responses used to exfiltrate or to overload | Not mitigated (PR-057 `UNBOUNDED_QUERY`, `PAGINATION`) | Pagination with a maximum page size |
| Database error text leaked to the client | Mitigated: generic 500 body from `core/exceptions.py` | Map integrity errors to 4xx so clients are not told "internal error" for bad input |
| Stored script in `label`, `name`, `notes`, `file_name` or payload executed in the browser | Mitigated where pages render values as React text | Keep rendering as text; never use `dangerouslySetInnerHTML` in the form renderer |
| Malicious definition file in the repository | Not applicable yet (no loader) | Schema validation, code review of definition changes, checksum recorded at import |

---

## 10. Security gaps

1. No tenant validation of `version_id` in `create_field`, `create_attachment_rule` and `create_signatory_rule`, and of `financial_year_id` and `compliance_item_id` in `create_instance`.
2. Instance writes, status changes and attachment records are open to every tenant member; no maker-checker; readiness is checked only in the browser.
3. No audit trail, no history and no actor on definitions, versions and instances.
4. No immutability for versions or for instances that back a filing.
5. Role check is a hard-coded set rather than permission codes.
6. JSON and long-text inputs are unvalidated and unbounded.
7. Instance payloads, which will contain personal and financial data, are returned in list responses to all members.
8. No pagination on list routes.
9. Integrity errors surface as 500.
10. Attachment records are not tied to stored, verifiable documents.
11. Security-relevant tests are limited to one direct-call test of the attachment-rule check (`backend/tests/test_mca_slice_endpoints.py`); no isolation or role test exists for this router.
