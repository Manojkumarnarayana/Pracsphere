# PR-024-meetings — REQUIREMENTS.md

## 1. Purpose

This document lists the testable requirements for **PR-024 — Meetings** and records, for each one, whether
the working tree satisfies it on 2026-10-03. Module code: `MTG`.

Status values: `Built` (the code does it), `Partial` (some of it), `Planned` (not implemented). Status is
a static reading of the source; nothing was executed.

---

## 2. Scope

Requirements cover the meeting master, meeting types (Board, AGM, EGM, committee, other), entity and
financial-year linkage, notice lifecycle, agenda, attendance and proxies, quorum, lifecycle status,
activity history, the REST API, the four screens, security, tenancy, audit, tests and documentation.

Resolutions and minutes are specified in [PR-025](../PR-025-resolutions-minutes/REQUIREMENTS.md).

---

## 3. Backend Requirements

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-MTG-BE-001 | The system must store a meeting with type, number, title, date, start and end time, mode, location, virtual link, notice date, chairperson, quorum figures, status and notes. | Built | `backend/app/models/meeting.py` |
| REQ-MTG-BE-002 | A meeting must reference an entity of the caller's tenant; an unknown or foreign entity must be rejected. | Built | `validate_entity_and_fy` in `backend/app/api/v1/meetings.py` |
| REQ-MTG-BE-003 | A linked financial year must belong to the same tenant and entity. | Built | `validate_entity_and_fy` |
| REQ-MTG-BE-004 | Meeting type must be one of a server-defined set covering Board, AGM, EGM, committee and other statutory meetings. | Partial | `meeting_type` is free text, upper-cased; no set is defined |
| REQ-MTG-BE-005 | Mode, quorum status, meeting status, attendance status and agenda status must each be validated against a server-defined set. | Planned | Router only upper-cases the values |
| REQ-MTG-BE-006 | Meeting status changes must follow a defined lifecycle; invalid transitions must be rejected. | Planned | `update_meeting` accepts any value |
| REQ-MTG-BE-007 | The system must record a notice for a meeting with status, issue date, recipients, linked document and shorter-notice consent. | Planned | Only `meetings.notice_date` exists |
| REQ-MTG-BE-008 | The system must evaluate the notice period against the versioned rule for the meeting type and entity class and store the rule version used. | Planned | No rule-engine link |
| REQ-MTG-BE-009 | The system must store attendees with name, type, attendance status, mode of attendance, proxy flag and the member represented. | Built | `backend/app/models/meeting_attendee.py`, `create_attendee` |
| REQ-MTG-BE-010 | Attendance and proxy details of an attendee must be updatable. | Built | `update_attendee` |
| REQ-MTG-BE-011 | An attendee must be linkable to a director (PR-009) or member (PR-010) of the same tenant, validated on write. | Planned | `attendee_reference_id` is an unvalidated string |
| REQ-MTG-BE-012 | The system must store ordered agenda items with number, title, description, type, status and a related-record reference. | Built | `backend/app/models/meeting_agenda_item.py`, `create_agenda_item`, `list_agenda` |
| REQ-MTG-BE-013 | Agenda items must be updatable. | Built | `update_agenda_item` |
| REQ-MTG-BE-014 | Attendees and agenda items added in error must be removable before the meeting is held. | Planned | No delete route |
| REQ-MTG-BE-015 | Quorum present must be derived from recorded attendance and compared with the quorum required by the applicable rule. | Planned | `quorum_present` and `quorum_status` are stored as entered |
| REQ-MTG-BE-016 | The system must provide a list of meetings with agenda, attendance, resolution and minutes roll-ups without one query per meeting. | Built | `list_meeting_summaries` |
| REQ-MTG-BE-017 | A concluded meeting must be locked against edits to its details, attendance and agenda. | Planned | No lock |
| REQ-MTG-BE-018 | Entity, financial year and meeting type must not change after creation. | Built | `MeetingUpdate` omits them |
| REQ-MTG-BE-019 | Date consistency must be validated: `end_at` not before `start_at`; `notice_date` not after `meeting_date`. | Planned | No validator |
| REQ-MTG-BE-020 | Business logic must live in a service layer, not in route handlers. | Planned | `backend/app/services/meetings/__init__.py` is empty |

---

## 4. Database Requirements

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-MTG-DB-001 | Tables `meetings`, `meeting_attendees`, `meeting_agenda_items` and `meeting_history` must exist with UUID primary keys and timestamps. | Built | `backend/migrations/versions/0024_meetings.py` |
| REQ-MTG-DB-002 | Every table must carry a non-null, indexed `tenant_id` with a foreign key to `tenants`. | Built | Migration; `ix_*_tenant_id` indexes |
| REQ-MTG-DB-003 | Child tables must reference `meetings.id` with an index. | Built | `ix_meeting_attendees_meeting_id`, `ix_meeting_agenda_items_meeting_id`, `ix_meeting_history_meeting_id` |
| REQ-MTG-DB-004 | `meetings.entity_id` and `meetings.financial_year_id` must be indexed foreign keys. | Built | `ix_meetings_entity_id`, `ix_meetings_financial_year_id` |
| REQ-MTG-DB-005 | Status and type columns must be constrained to permitted values. | Planned | No check constraint or enum |
| REQ-MTG-DB-006 | Meeting number must be unique per tenant, entity and meeting type when present. | Planned | No unique constraint |
| REQ-MTG-DB-007 | Composite indexes must support listing by tenant and date, and by tenant and entity. | Planned | Single-column indexes only |
| REQ-MTG-DB-008 | Meeting records must not be hard-deleted when an entity is deleted. | Planned | `entity_id` is `ON DELETE CASCADE` |
| REQ-MTG-DB-009 | `meeting_history` must record the acting user. | Planned | No actor column |
| REQ-MTG-DB-010 | All schema changes must be delivered through Alembic migrations. | Built | `0024_meetings` |

---

## 5. API Requirements

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-MTG-API-001 | `GET /api/v1/meetings` must list the tenant's meetings with filters for entity, type and status. | Built | `list_meetings` |
| REQ-MTG-API-002 | `GET /api/v1/meetings/summary` must return meetings with roll-up counts and minutes status. | Built | `list_meeting_summaries` |
| REQ-MTG-API-003 | `POST /api/v1/meetings` must create a meeting and return 201. | Built | `create_meeting` |
| REQ-MTG-API-004 | `GET` and `PATCH /api/v1/meetings/{meeting_id}` must read and update one meeting, returning 404 outside the tenant. | Built | `get_meeting`, `update_meeting`, `get_meeting_or_404` |
| REQ-MTG-API-005 | Attendee routes must list, create and update attendees of a meeting. | Built | `list_attendees`, `create_attendee`, `update_attendee` |
| REQ-MTG-API-006 | Agenda routes must list, create and update agenda items of a meeting. | Built | `list_agenda`, `create_agenda_item`, `update_agenda_item` |
| REQ-MTG-API-007 | `GET /api/v1/meetings/{meeting_id}/history` must return the activity history, newest first. | Built | `list_history` |
| REQ-MTG-API-008 | List endpoints must be paginated with a bounded page size. | Planned | No `limit` / `offset` |
| REQ-MTG-API-009 | A `PATCH` that sends `null` for a required field must be rejected with 422 or ignored, never accepted. | Partial | Guarded in `update_attendee` and `update_agenda_item`; not in `update_meeting` |
| REQ-MTG-API-010 | Errors must use the standard body with `detail` and `error{code,message,request_id}`. | Built | `backend/app/core/exceptions.py` |
| REQ-MTG-API-011 | Notice, lifecycle-transition and quorum-evaluation endpoints must exist. | Planned | Not declared |
| REQ-MTG-API-012 | Responses must expose `created_at` on history rows so clients can show when an event happened. | Planned | `MeetingHistoryRead` has no timestamp other than the optional `event_at` |

---

## 6. Frontend Requirements

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-MTG-FE-001 | `#meetings` must show a meetings dashboard with summary cards and a table of meetings. | Built | `MeetingsDashboardPage.tsx` — four `StatCard`s, type and status charts, tabbed table, calendar, from `listMeetingSummaries` |
| REQ-MTG-FE-002 | The dashboard must filter by entity, meeting type, date and status, and re-query when a filter changes. | Partial | Entity, type, status and search filters applied client-side to the loaded summaries; no date filter |
| REQ-MTG-FE-003 | `#meetings/<id>` must show meeting details, agenda, attendance and history. | Partial | `MeetingDetailsPage.tsx` — wired, read-only; `virtual_link` and `notes` not shown |
| REQ-MTG-FE-004 | `#meetings/board` must show the Board Meetings screen from the mock. | Partial | `BoardMeetingsPage.tsx` → `components/MeetingRegister.tsx`; no Generate Notice or Record Attendance |
| REQ-MTG-FE-005 | `#meetings/agm` must show the AGM screen from the mock. | Partial | `AgmPage.tsx` → `MeetingRegister` (`AGM`); no AGM due date or report linkage |
| REQ-MTG-FE-006 | Users with the right permission must be able to create and edit a meeting, add agenda items and attendees, and record attendance from the UI. | Partial | `CreateMeetingModal` calls `createMeeting`; `updateMeeting` unused; no attendee or agenda client functions |
| REQ-MTG-FE-007 | Screens must show entity names and financial-year labels, not identifiers. | Partial | Dashboard and registers show `legal_name` and `financial_year_label`; `MeetingDetailsPage` renders `entity_id` and `financial_year_id` |
| REQ-MTG-FE-008 | Screens must show loading, empty and error states using the shared `QueryState` pattern. | Partial | Dashboard and registers use `QueryState`; details page has a skeleton but no error state |
| REQ-MTG-FE-009 | Screens must use the shared `ui` primitives and tokens defined in root `DESIGN.md`. | Partial | Dashboard and registers use the primitives; details page uses antd `Card` / `Descriptions` / `Tag` |
| REQ-MTG-FE-010 | Data fetching must be tenant-keyed through `useTenantQuery`. | Partial | Dashboard, registers and `MeetingPanel` use it; details page uses `useEffect` and local state |
| REQ-MTG-FE-011 | The sidebar must expose Meetings Dashboard, Board Meetings and AGM. | Built | `frontend/src/app/navigation.ts` |
| REQ-MTG-FE-012 | Actions the user is not permitted to perform must be hidden or disabled. | Planned | Create Meeting is shown to every member; `frontend/src/app/permissions.ts` is a placeholder |

---

## 7. Security, Tenancy and Audit Requirements

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-MTG-SEC-001 | Every route must require a valid bearer token. | Built | `get_tenant_context` → `get_current_user` |
| REQ-MTG-SEC-002 | Mutations must be restricted to authorised users. | Partial | `require_admin` role check (`owner`, `admin`, `superuser`) |
| REQ-MTG-SEC-003 | Authorization must use permission codes from the RBAC catalogue. | Planned | Router does not call `require_permission_code` |
| REQ-MTG-SEC-004 | Marking a meeting concluded or closed must require a second approver. | Planned | No maker-checker |
| REQ-MTG-SEC-005 | Users must not be able to insert arbitrary lifecycle events into the history. | Planned | `create_history` accepts any event |
| REQ-MTG-SEC-006 | A stored virtual-meeting link must be restricted to the `https` scheme. | Planned | No validation |
| REQ-MTG-TEN-001 | Every query must filter by the caller's tenant. | Built | All statements in `backend/app/api/v1/meetings.py` |
| REQ-MTG-TEN-002 | A record of another tenant must be reported as not found. | Built | `get_meeting_or_404`, child lookups |
| REQ-MTG-TEN-003 | `tenant_id` on created rows must come from the tenant context, never from the request body. | Built | `create_*` handlers |
| REQ-MTG-TEN-004 | References to directors, members and related records must be validated within the tenant. | Planned | Reference fields are free text |
| REQ-MTG-AUD-001 | Creation and meeting-status changes must be written to `meeting_history`. | Built | `create_meeting`, `update_meeting` |
| REQ-MTG-AUD-002 | Attendance-status and agenda-status changes must be written to `meeting_history`. | Built | `update_attendee`, `update_agenda_item` |
| REQ-MTG-AUD-003 | Every history row must identify the acting user. | Planned | No actor column |
| REQ-MTG-AUD-004 | Changes to dates, venue, notice date, chairperson and quorum must be recorded with before and after values. | Planned | Not recorded |
| REQ-MTG-AUD-005 | Mutations must emit an event to the central audit log. | Planned | `backend/app/audit/*` are placeholders |

---

## 8. Testing and Documentation Requirements

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-MTG-TEST-001 | Model tests must exist for the four models. | Built | `backend/tests/test_meeting_models.py` |
| REQ-MTG-TEST-002 | The summary endpoint must be tested for roll-ups, query count and tenant scoping. | Built | `backend/tests/test_meetings_records.py` (three tests) |
| REQ-MTG-TEST-003 | Each create and update handler must have behaviour tests including history rows. | Planned | None |
| REQ-MTG-TEST-004 | Each route must have a tenant-isolation test. | Partial | Summary endpoint only |
| REQ-MTG-TEST-005 | Each mutation must have an authorization test for a non-admin member. | Planned | None |
| REQ-MTG-TEST-006 | Frontend tests must cover the dashboard and details screens. | Planned | None |
| REQ-MTG-TEST-007 | The migration must be verified by upgrade and downgrade on a clean database. | Planned | Not executed in this review |
| REQ-MTG-DOC-001 | The spec folder must contain the twelve standard documents. | Built | This folder |
| REQ-MTG-DOC-002 | `docs/secretarial/meetings.md`, `notices.md`, `agendas.md`, `attendance.md` and `proxy.md` must describe the domain and map it to this module. | Built | Each file has content and links to `specs/PR-024-meetings/README.md` (static check, 2026-10-03) |

---

## 9. Summary

| Group | Built | Partial | Planned | Total |
| --- | --- | --- | --- | --- |
| Backend (`BE`) | 9 | 1 | 10 | 20 |
| Database (`DB`) | 5 | 0 | 5 | 10 |
| API | 8 | 1 | 3 | 12 |
| Frontend (`FE`) | 2 | 9 | 1 | 12 |
| Security (`SEC`) | 1 | 1 | 4 | 6 |
| Tenancy (`TEN`) | 3 | 0 | 1 | 4 |
| Audit (`AUD`) | 2 | 0 | 3 | 5 |
| Testing (`TEST`) | 2 | 1 | 4 | 7 |
| Documentation (`DOC`) | 2 | 0 | 0 | 2 |
| **Total** | **34** | **13** | **31** | **78** |

The built requirements are the storage and CRUD layer. The planned requirements are what turns stored
fields into a governed meeting record: controlled values, notice lifecycle, rule evaluation, locking,
attribution, permissions and a UI that can edit meetings and record attendance and agenda.
