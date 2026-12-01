# PR-025-resolutions-minutes — REQUIREMENTS.md

## 1. Purpose

This document lists the requirements for **PR-025 — Resolutions & Minutes**. Each requirement is one testable statement with a status: `Built`, `Partial` or `Planned`. Status reflects a static review of the working tree on 2026-10-03; nothing was executed.

Module code: `RES`.

---

## 2. Scope

Resolution master, minutes master, meeting linkage, drafting, approval, reusable clauses, history and versions, tenant-scoped API, screens, migrations and tests. Meetings themselves are PR-024; filing is PR-020; document storage is PR-013.

---

## 3. Database requirements

| ID | Requirement | Status | Evidence / note |
|---|---|---|---|
| REQ-RES-DB-001 | A `resolutions` table must store one row per resolution with `tenant_id`, `entity_id` and an optional `meeting_id`. | Built | `backend/app/models/resolution.py` |
| REQ-RES-DB-002 | A `meeting_minutes` table must allow at most one row per `(tenant_id, meeting_id)`. | Built | `uq_meeting_minutes_tenant_meeting` |
| REQ-RES-DB-003 | A `resolution_history` table must store events with type, from / to status, notes, version, replaced wording and actor. | Built | `resolution_history.py`; columns added in `0052_meetings_records.py` |
| REQ-RES-DB-004 | Every table must carry a non-null, indexed `tenant_id` with a foreign key to `tenants.id`. | Built | Migrations `0025`, `0052` |
| REQ-RES-DB-005 | Minutes must have a version table holding a snapshot after each change. | Built | `meeting_minutes_versions` |
| REQ-RES-DB-006 | Review comments on minutes must be stored with author and resolution details. | Built | `meeting_minutes_comments` |
| REQ-RES-DB-007 | Type, class, result and status columns must be constrained to the documented vocabulary. | Planned | All are unconstrained `String` |
| REQ-RES-DB-008 | Vote counts must be stored as numeric values. | Planned | `votes_*` are `String(80)` |
| REQ-RES-DB-009 | A resolution number must be unique within a tenant, entity and numbering series. | Planned | No unique constraint |
| REQ-RES-DB-010 | Reusable clauses and resolution templates must be stored in versioned tables. | Planned | No table |
| REQ-RES-DB-011 | Approval and signing must reference the acting users; resolution history must reference the actor by id. | Partial | Versions and comments have user FKs; minutes have no reviewer / approver / signer columns; history has `actor_name` only |
| REQ-RES-DB-012 | Signed minutes must reference a stored document rather than a free-text string. | Planned | `document_reference` is `String(160)` |
| REQ-RES-DB-013 | Indexes must cover the list filters and every foreign key. | Partial | No index on `status`, `changed_by_user_id`, `author_user_id` |

---

## 4. Backend requirements

| ID | Requirement | Status | Evidence / note |
|---|---|---|---|
| REQ-RES-BE-001 | Creating a resolution must reject an entity that is not in the caller's tenant. | Built | `create_resolution` → 400 |
| REQ-RES-BE-002 | A linked meeting must be in the caller's tenant and belong to the same entity. | Built | 404 / 400 |
| REQ-RES-BE-003 | Code-like values must be normalised to upper case on write. | Built | All mutating handlers |
| REQ-RES-BE-004 | Updates must be partial: only fields present in the request change. | Built | `model_dump(exclude_unset=True)` |
| REQ-RES-BE-005 | Creating minutes for a meeting that already has minutes must fail with 409. | Built | `IntegrityError` → 409 |
| REQ-RES-BE-006 | Changing the text of approved or signed minutes must require a revision note and start a new draft version without the old approval or signature. | Built | `update_minutes`; `test_revising_signed_legacy_minutes_keeps_the_signed_version_and_reopens_a_draft` |
| REQ-RES-BE-007 | Changing the subject or text of a final or decided resolution must require a revision note, and every wording change must keep the replaced wording. | Built | `update_resolution`; three tests in `test_meetings_records.py` |
| REQ-RES-BE-008 | Every effective minutes change must append a version snapshot with the actor. | Built | `snapshot_minutes` |
| REQ-RES-BE-009 | AI-sourced minutes must not be approved before a human review is recorded, and provenance must not be clearable. | Partial | Status-based guard; review self-asserted |
| REQ-RES-BE-010 | Resolution status changes must follow a defined lifecycle. | Planned | Any string accepted |
| REQ-RES-BE-011 | Minutes must move draft → review → approved → signed in order. | Planned | Ordering only in the UI |
| REQ-RES-BE-012 | Minutes approval must be refused while review comments are open and when the approver drafted the minutes. | Planned | UI-only comment check; no drafter recorded |
| REQ-RES-BE-013 | Votes, dates, result and form code of a decided resolution must be locked like its wording. | Planned | Freely editable |
| REQ-RES-BE-014 | A passed result must require `passed_on`; `filing_required` must require a valid `form_code`. | Planned | No cross-field validation |
| REQ-RES-BE-015 | Drafts must be creatable from reusable clauses and templates. | Planned | No code |
| REQ-RES-BE-016 | A passed resolution that requires filing must create or link an event filing. | Planned | No call into PR-020 |
| REQ-RES-BE-017 | List queries must be paginated and bounded. | Planned | All list handlers return every row |
| REQ-RES-BE-018 | `null` for a non-nullable resolution field in a patch must be rejected with 422. | Planned | `status`, `result`, `filing_required` accept `null` |

---

## 5. API requirements

| ID | Requirement | Status | Evidence / note |
|---|---|---|---|
| REQ-RES-API-001 | `GET /api/v1/resolutions` must list the tenant's resolutions newest first, filterable by `entity_id`, `meeting_id`, `status`. | Built | `list_resolutions` |
| REQ-RES-API-002 | `POST`, `GET` and `PATCH` on `/api/v1/resolutions[/{resolution_id}]` must create, read and update, returning 404 outside the tenant. | Built | `create_resolution`, `get_resolution`, `update_resolution` |
| REQ-RES-API-003 | `GET` and `POST /api/v1/meetings/{meeting_id}/minutes` and `PATCH /api/v1/minutes/{minutes_id}` must read, create and update minutes. | Built | `get_minutes`, `create_minutes`, `update_minutes` |
| REQ-RES-API-004 | `GET /api/v1/meetings/{meeting_id}/minutes/versions` must list versions newest first. | Built | `list_minutes_versions` |
| REQ-RES-API-005 | Comments must be listable, creatable and resolvable through `/meetings/{meeting_id}/minutes/comments` and `/minutes-comments/{comment_id}`. | Built | Three handlers |
| REQ-RES-API-006 | `GET` and `POST /api/v1/resolutions/{resolution_id}/history` must list and add history. | Built | Two handlers |
| REQ-RES-API-007 | Read models must expose `version_number`, `created_at` and history actor and replaced wording. | Built | `ResolutionRead`, `MinutesRead`, `ResolutionHistoryRead` |
| REQ-RES-API-008 | The list must also filter by type, class, result, filing-required and date range, server-side. | Planned | — |
| REQ-RES-API-009 | Resolution type, class and meeting link must be correctable before finalisation. | Planned | Absent from `ResolutionUpdate` |
| REQ-RES-API-010 | Workflow actions (submit for review, approve, sign) must be explicit endpoints recording the actor. | Planned | Generic patch |
| REQ-RES-API-011 | Clause and template endpoints must exist. | Planned | — |

---

## 6. Frontend requirements

| ID | Requirement | Status | Evidence / note |
|---|---|---|---|
| REQ-RES-FE-001 | `#resolutions` must list the tenant's resolutions with summary cards, filters, search and export. | Built | `ResolutionsPage.tsx` |
| REQ-RES-FE-002 | Users must be able to record a resolution from `#resolutions`. | Built | Create modal → `createResolution` |
| REQ-RES-FE-003 | Users must be able to edit a resolution and view its history. | Planned | `updateResolution` unused; no history client |
| REQ-RES-FE-004 | `#meetings/<id>/minutes` must let users draft, save, send for review, approve and mark signed. | Built | `MeetingMinutesPage.tsx` |
| REQ-RES-FE-005 | The minutes page must show and manage review comments and list versions. | Built | Comments panel, Versions tab |
| REQ-RES-FE-006 | Editing approved or signed minutes must ask for a revision note. | Built | `Start a New Version` modal on 409 |
| REQ-RES-FE-007 | Meeting screens must link to their minutes. | Partial | Dashboard and Board / AGM registers link; `MeetingDetailsPage` does not |
| REQ-RES-FE-008 | Every screen must show loading, empty and error states. | Partial | `QueryState` on main queries; secondary queries on the minutes page have none |
| REQ-RES-FE-009 | Screens must use the shared `ui` primitives and `DESIGN.md` tokens. | Built | `Page`, `StatGrid`, `SectionCard`, `FilterBar`, `StatusTag`, `KeyValueGrid`, `QueryState` |
| REQ-RES-FE-010 | Actions must be hidden or disabled for users without permission. | Planned | No permission-aware UI |
| REQ-RES-FE-011 | A template / clause library screen must match mock 8.5. | Partial | `#templates` is the PR-013 `TemplateLibraryPage` (document templates, `RESOLUTIONS` category); not linked to resolutions, no clause library |

---

## 7. Security, tenancy and audit requirements

| ID | Requirement | Status | Evidence / note |
|---|---|---|---|
| REQ-RES-SEC-001 | Every endpoint must require a valid Bearer token. | Built | `get_tenant_context` → `get_current_user` |
| REQ-RES-SEC-002 | Mutations must be restricted to authorised roles. | Built | `require_admin` on all seven mutating routes |
| REQ-RES-SEC-003 | Authorization must use named permission codes. | Planned | None defined |
| REQ-RES-SEC-004 | Approved / signed minutes and decided resolutions must not be overwritten. | Partial | Wording locked and versioned; other resolution fields editable |
| REQ-RES-TEN-001 | Every query must be filtered by the tenant in `TenantContext`. | Built | All `select(...)` in the router |
| REQ-RES-TEN-002 | Referenced entity, meeting, minutes and resolution must be validated in the same tenant. | Built | Lookup helpers |
| REQ-RES-TEN-003 | A record of another tenant must return 404, not 403. | Built | Tenant-filtered lookups |
| REQ-RES-AUD-001 | Resolution creation, wording revision and status change must be recorded with the actor. | Built | `resolution_history` with `actor_name` |
| REQ-RES-AUD-002 | Minutes creation and every change must be recorded with the actor. | Built | `meeting_minutes_versions` |
| REQ-RES-AUD-003 | History and versions must be append-only and protected at the database level. | Partial | No update / delete routes; no database protection; manual history accepts arbitrary events |

---

## 8. Testing and documentation requirements

| ID | Requirement | Status | Evidence / note |
|---|---|---|---|
| REQ-RES-TEST-001 | Model tests must cover the original three models. | Built | `test_resolution_models.py` |
| REQ-RES-TEST-002 | Record-locking, versioning, AI guard, comment and admin rules must have handler tests. | Built | `test_meetings_records.py` |
| REQ-RES-TEST-003 | HTTP-level API tests must cover every endpoint's success and error paths. | Planned | — |
| REQ-RES-TEST-004 | Tenant-isolation tests must prove cross-tenant reads and writes fail on every route. | Partial | Only `update_minutes` |
| REQ-RES-TEST-005 | Migration and frontend tests must exist. | Planned | — |
| REQ-RES-DOC-001 | The spec folder must contain the 12 standard documents. | Built | This folder |
| REQ-RES-DOC-002 | Domain documentation must explain resolutions and minutes. | Partial | `docs/secretarial/resolutions.md`, `docs/secretarial/minutes.md` are maintained separately |

---

## 9. Summary

| Group | Built | Partial | Planned |
|---|---|---|---|
| Database (13) | 6 | 2 | 5 |
| Backend (18) | 8 | 1 | 9 |
| API (11) | 7 | 0 | 4 |
| Frontend (11) | 6 | 2 | 3 |
| Security / tenancy / audit (10) | 7 | 2 | 1 |
| Testing / documentation (7) | 3 | 2 | 2 |

The master-plan items not yet started are **reusable clauses** and a server-enforced **approval** with maker-checker separation.
