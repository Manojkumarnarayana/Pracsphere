# PR-035-regulatory-updates — SPEC.md

## 1. Specification

| Field | Value |
|---|---|
| ID | PR-035 |
| Name | Regulatory Updates |
| Product | PracROC |
| Status | Partial — backend CRUD, dashboard, impact analysis and frontend mutations built; mapping to rules / forms, vocabulary enforcement and an MCA feed not built |
| Priority | Medium (feature batch after the compliance core, before schemes and communications) |
| Type | Feature batch (models, migration, schemas, router, frontend, tests) |
| Dependencies | PR-001, PR-002, PR-003, PR-006, PR-034 (migration parent); consumers PR-014, PR-016, PR-017, PR-036, PR-037, PR-045 |

Module code for requirement IDs: `REG`.

---

## 2. Purpose

Indian corporate compliance changes continuously: the MCA issues notifications and circulars under the Companies Act 2013 and the LLP Act 2008, amends rules, extends filing due dates, revises e-forms and updates XBRL taxonomies. A practice that files for many entities must capture each change once, decide which entities, modules and forms it touches, assign ownership, and show that the change was acknowledged and implemented. PR-035 provides that register and its audit trail. It stores and manages updates; it does not interpret law.

> Statutory references are for orientation. Due dates, fees, thresholds and form versions change; the authoritative values must be held in versioned compliance rules and form definitions and verified against current MCA notifications. Nothing recorded in this module changes those values automatically.

---

## 3. Objectives

1. Record each regulatory update once per tenant with authority, type, title, summary, dates and provenance.
2. Record who must act and by when (`action_required`, `action_due_date`) and track acknowledgement and implementation separately from the record's lifecycle status.
3. Map an update to the entities, modules and MCA forms it affects, with an owner, a deadline and flags for due-date and system-change impact.
4. Keep an append-only history of status transitions and manual notes per update.
5. Expose tenant-scoped APIs and a dashboard, a details record and an impact-analysis screen that match mock screens `16.2` and `16.3`.
6. Feed later batches: compliance rule re-versioning (PR-014), form revisions (PR-017), work tasks (PR-016) and notifications (PR-037/PR-045).

---

## 4. Scope

### In scope

- Tables `regulatory_updates`, `regulatory_update_impacts`, `regulatory_update_history`.
- Ten REST routes under `/api/v1` (list/create/get/patch updates; list/create impacts per update; tenant-wide impact register; patch impact; list/create history).
- Dashboard with summary counts and search; details record with impacts and history; impact-analysis screen.
- Model tests and impact-register query tests.

### Out of scope

- Automated feed from MCA (PR-033 adapters), AI summarisation (PR-044), scheme management (PR-036), reminders (PR-015), communications (PR-037), task generation (PR-016), rule/form versioning (PR-014/PR-017).

---

## 5. Domain model and business rules

### 5.1 Concepts

| Concept | Table | Meaning |
|---|---|---|
| Regulatory update | `regulatory_updates` | One notification, circular, rule, amendment, extension, form revision, taxonomy change or advisory, as recorded by the tenant |
| Impact | `regulatory_update_impacts` | One consequence of an update for an entity and/or module: what is affected, who owns it, by when |
| History event | `regulatory_update_history` | One dated event on an update: creation, status change, or a manually added note or reference |

### 5.2 Classification fields (free text, upper-cased by the router)

- `authority` (required): the issuing body, e.g. `MCA`, `ROC`, `SEBI`, `RBI`, `IBBI`. The router upper-cases it on create; the model has no enum.
- `update_type` (required): e.g. `NOTIFICATION`, `CIRCULAR`, `RULE`, `AMENDMENT`, `FILING_EXTENSION`, `FORM_REVISION`, `XBRL_TAXONOMY`, `ADVISORY`. These values are the recommended vocabulary for the master-plan deliverables; the code does not enforce them.
- `affected_module`: module code such as `ANNUAL_FILING`, `EVENT_FILING`, `LLP`, `XBRL`, `DSC`, `MEETINGS`, `REGISTERS`. Not validated against any list.
- `impact_level`: `HIGH` / `MEDIUM` / `LOW`; `null` until assessed (comment in `regulatory_update.py`).
- `applicability_scope`: free text such as `ALL_COMPANIES`, `LISTED`, `LLP`, `SMALL_COMPANY`.

### 5.3 Three status fields on an update

| Field | Default (model and migration) | Values written or read by code | Enforcement |
|---|---|---|---|
| `status` | `ACTIVE` | `ACTIVE` default; any upper-cased string accepted; a change writes a `STATUS_CHANGED` history row | None |
| `acknowledgement_status` | `UNACKNOWLEDGED` | Dashboard counts rows equal to `ACKNOWLEDGED` | None |
| `implementation_status` | `NOT_STARTED` | Dashboard counts rows equal to `COMPLETED` | None |

Recommended (Planned) vocabularies, aligned to mock `16.2` ("New, Reviewed, Action Required, Archived") and `16.3` ("Not Reviewed, Action Required, In Progress, Completed"):

```text
status:                 ACTIVE -> ARCHIVED | SUPERSEDED | WITHDRAWN
acknowledgement_status: UNACKNOWLEDGED -> ACKNOWLEDGED -> REVIEWED
implementation_status:  NOT_STARTED -> IN_PROGRESS -> COMPLETED | NOT_APPLICABLE
```

### 5.4 Impact rules as built

- `impact_type` is required (min length 2) and upper-cased; `module_code` is optional and upper-cased.
- `entity_id`, when supplied, must belong to the caller's tenant; otherwise `400 Invalid entity`.
- `affected_forms` is a comma-separated string of MCA form codes (model comment: `"AOC-4, MGT-7"`).
- `due_date_impact` and `system_change_required` are tri-state: `null` means not assessed.
- `implementation_status` defaults to `NOT_STARTED`; `deadline` and `owner_reference` are free.
- `entity_id` and `impact_type` cannot be changed by PATCH (absent from `RegulatoryUpdateImpactUpdate`).

### 5.5 History rules as built

- `create_regulatory_update` writes `event_type="REGULATORY_UPDATE_CREATED"`, `to_status=<status>`, `related_reference_type="SOURCE"`, `related_reference_id=<source_reference>`.
- `update_regulatory_update` writes `event_type="STATUS_CHANGED"` with `from_status` / `to_status` only when `status` changes.
- `create_history` accepts any `event_type` (upper-cased) with optional statuses, `event_at`, reference type/id and notes.
- History rows are never updated or deleted by the router. There is no actor column; the actor is not recorded.

### 5.6 Immutability as built

- `authority`, `update_type` and `title` are absent from `RegulatoryUpdateUpdate`, so they cannot be changed after creation through the API.
- No DELETE route exists for any of the three resources.

---

## 6. Architecture and flow

```text
Analyst reads MCA notification / circular / rule / form revision
        |
        v
POST /api/v1/regulatory-updates  (owner/admin/superuser)
        |  writes regulatory_updates + history REGULATORY_UPDATE_CREATED
        v
Assess impact: POST /regulatory-updates/{id}/impacts per entity / module / form
        |  entity_id validated inside tenant
        v
Track: PATCH /regulatory-updates/{id} (acknowledgement, implementation, status)
       PATCH /regulatory-update-impacts/{impact_id} (owner, deadline, status)
        |  status change -> history STATUS_CHANGED
        v
Review: GET /regulatory-updates (dashboard), GET /regulatory-update-impacts (register),
        GET /regulatory-updates/{id} + /impacts + /history (details)
        |
        v  (Planned, not linked in code)
Compliance rule version (PR-014) / form version (PR-017) / work task (PR-016) / notification (PR-037)
```

Request pipeline: `RequestContextMiddleware` (request id) → `get_current_user` (Bearer JWT) → `get_tenant_context` (`X-Tenant-ID`, membership) → handler → SQLAlchemy session from `get_db` → error envelope from `core/exceptions.py`.

---

## 7. Data model summary

| Table | Key columns | Tenant | Indexes (migration) |
|---|---|---|---|
| `regulatory_updates` | `authority`, `update_type`, `title`, dates, references, `impact_level`, `action_required`, `action_due_date`, three statuses | `tenant_id` FK CASCADE | `tenant_id`, `authority`, `effective_date`, `status` |
| `regulatory_update_impacts` | `update_id`, `entity_id` (SET NULL), `module_code`, `impact_type`, `affected_forms`, `due_date_impact`, `system_change_required`, `deadline`, `implementation_status` | `tenant_id` FK CASCADE | `tenant_id`, `update_id`, `entity_id` |
| `regulatory_update_history` | `update_id`, `event_type`, `from_status`, `to_status`, `event_at`, `related_reference_*` | `tenant_id` FK CASCADE | `tenant_id`, `update_id` |

Full column tables in `DATABASE.md`.

---

## 8. API summary

| Method | Path | Guard |
|---|---|---|
| GET | `/api/v1/regulatory-updates` | member |
| POST | `/api/v1/regulatory-updates` | owner/admin/superuser |
| GET | `/api/v1/regulatory-updates/{update_id}` | member |
| PATCH | `/api/v1/regulatory-updates/{update_id}` | owner/admin/superuser |
| GET | `/api/v1/regulatory-updates/{update_id}/impacts` | member |
| POST | `/api/v1/regulatory-updates/{update_id}/impacts` | owner/admin/superuser |
| GET | `/api/v1/regulatory-update-impacts` | member |
| PATCH | `/api/v1/regulatory-update-impacts/{impact_id}` | owner/admin/superuser |
| GET | `/api/v1/regulatory-updates/{update_id}/history` | member |
| POST | `/api/v1/regulatory-updates/{update_id}/history` | owner/admin/superuser |

Details in `API.md`.

---

## 9. Frontend summary

| Hash | Component | State |
|---|---|---|
| `#regulatory-updates` | `RegulatoryUpdatesDashboardPage` | Wired: 4 stat cards, search, table of updates |
| `#regulatory-updates/<id>` | `RegulatoryUpdateDetailsPage` | Wired: descriptions, impacts table, history table; no actions |
| `#regulatory-updates/impact-analysis` | `RegulatoryImpactAnalysisPage` | Built; `?update=<id>` selects the update |

Sidebar group `Regulatory Updates` (icon `Megaphone`) with children Regulatory Dashboard, Impact Analysis, MCA Schemes (`#schemes`, PR-036). Details in `FRONTEND.md`.

---

## 10. Platform-rule compliance

| Rule | As built | Gap |
|---|---|---|
| 1 No MCA form logic in UI | Pages render data only | — |
| 2 Configurable, versioned compliance rules | Updates record that a rule changed but do not version a rule | Link impacts to `compliance_rules` versions (PR-014); Planned |
| 3 Tenant isolation | Every query filters `tenant_id`; entity reference checked in tenant | Impact PATCH does not re-check the parent update (same tenant filter applies) — acceptable |
| 4 Audit sensitive mutations | Module history table on create and status change | Acknowledgement/implementation/impact changes unlogged; no actor; no central audit (`backend/app/audit/*` placeholders) |
| 5 Human review of AI data | No AI in this batch | — |
| 6 Never overwrite filing evidence | `document_reference` is a string; no file handling | — |
| 7 Schema change via migrations | `0035_regulatory_updates`, `0052_documents_slice` | Model declares fewer indexes than the migration creates |
| 8 Integration adapters, no portal HTML | No MCA call; manual entry | Automated feed Planned via PR-033 |
| 9 Preserve history / provenance | `source_reference`, `source_url_reference`, `document_reference` stored; history append-only | No actor; no versioning of update text after edit |
| 10 Maker-checker | None | Acknowledge/implement by a second user Planned |
| 11 Acceptance checklist | `ACCEPTANCE.md` not signed | Open |

---

## 11. Non-functional requirements

- Lists must be bounded: `limit`/`offset` or cursor pagination with a server-side cap (Planned; see `docs/api/pagination.md`).
- Search (`q`) uses `ILIKE` on `title`, `summary`, `source_reference`; acceptable for tenant-sized tables, no trigram index.
- Dates are `Date` columns; timestamps are timezone-aware; the `TimestampMixin` default uses naive `datetime.utcnow` (platform-wide).
- Frontend must show loading, empty and error states and work at 1280 px and narrower (Planned; current pages use fixed `maxWidth`).
- No PII beyond free-text `owner_reference`; see `SECURITY.md`.

---

## 12. Risks and open questions

1. Free-text vocabularies will fragment (`CIRCULAR` vs `CIRCULARS`), breaking dashboard counts and filters. Decide whether to enforce with `CHECK` constraints, Pydantic `Literal`s or a tenant-configurable list.
2. `affected_forms` as a comma-separated string cannot be joined to `mca_form_definitions`; a child table or array column is needed for real mapping.
3. Nine `0052_*` revisions (including `0052_documents_slice`, which adds this module's later columns) share `down_revision = "0051_release_acceptance"`; the empty merge revision `0053_mockscreen_merge` joins them into one head. Downgrading across the merge needs care (see `MIGRATION.md`).
4. Should acknowledgement require a different user from the creator (maker-checker)? Not decided.
5. Who may read updates: any member today. If updates carry client-sensitive impact notes, a read permission may be needed.
6. Automated feed source and de-duplication key (e.g. `authority` + `source_reference`) are undefined; there is no unique constraint today.

---

## 13. Definition of done

- [x] Models, migration, schemas, router, routes and sidebar exist (verified statically).
- [ ] Status vocabularies enforced and documented.
- [ ] Impact rows link to compliance rule, form version and task records.
- [ ] Every mutation writes a history row with actor.
- [ ] Pagination on all list routes.
- [ ] Permission codes for read and manage, seeded and enforced.
- [ ] Dashboard, details and impact-analysis screens match mocks `16.2`/`16.3` with loading/empty/error states, filters and actions.
- [ ] Frontend API client exposes create/patch functions with types equal to the Pydantic schemas.
- [ ] API, tenant-isolation, authorization and frontend tests exist and pass (not executed in this review).
- [ ] `ACCEPTANCE.md` signed.
