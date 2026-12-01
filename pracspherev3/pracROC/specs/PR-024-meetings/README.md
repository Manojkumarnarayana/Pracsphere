# PR-024-meetings — README.md

## Overview

PR-024 delivers the meeting master for company-secretarial work: one record per Board meeting, annual
general meeting (AGM), extraordinary general meeting (EGM), committee meeting or other statutory meeting
of an entity, with its date and time, venue or virtual mode, notice date, chairperson, quorum figures,
attendee list (including proxies), agenda items and an activity history.

In the core platform flow (Entity master → Event / Financial year → Compliance rule engine → Checklist →
Document collection → Form preparation → Validation → Maker-checker review → MCA filing → SRN / challan /
acknowledgement → Statutory register update → Audit trail → Permanent compliance history) a meeting is the
corporate event that authorises most filings: a Board or members' resolution is passed at a meeting, the
resolution triggers an event filing (PR-020) or forms part of the annual cycle (PR-019), and the minutes
are kept in the minutes book (PR-025, PR-026). PR-024 supplies the meeting record that PR-025 attaches
resolutions and minutes to.

As built, the batch provides four tables, thirteen REST endpoints (including a summary list that rolls
up agenda, attendance, resolution and minutes counts), four wired screens (dashboard, Board meetings and
AGM registers, read-only details) with a create-meeting modal, four model-construction tests and three
summary-endpoint tests. Every classification
is stored as typed in by an owner or admin through the API: meeting type, mode, quorum status, meeting
status, attendance status and agenda status are free-text strings that the router only upper-cases.
Nothing is derived — quorum is not computed from attendance, notice periods are not checked, and there
is no notice document, notice status or dispatch. The frontend can create a meeting but cannot edit one
or enter agenda items, attendees or attendance.

> Statutory references in this folder are for orientation. Due dates, notice periods, quorum thresholds
> and form versions change; the authoritative values must be held in versioned compliance rules and form
> definitions and verified against current MCA notifications and the Secretarial Standards in force.

---

## Specification ID

`PR-024-meetings`

---

## Status

| Area | Status | Evidence |
| --- | --- | --- |
| Tables `meetings`, `meeting_attendees`, `meeting_agenda_items`, `meeting_history` | Built | `backend/app/models/meeting.py`, `meeting_attendee.py`, `meeting_agenda_item.py`, `meeting_history.py`; `backend/migrations/versions/0024_meetings.py` |
| Migration `0024_meetings` (revises `0023_dsc`) | Built | `backend/migrations/versions/0024_meetings.py` |
| Pydantic schemas (12 classes) | Built | `backend/app/schemas/meetings.py` |
| Meeting list / summary / create / read / update API | Built | `backend/app/api/v1/meetings.py` |
| Attendee and agenda list / create / update API | Built | Same router; no delete |
| History list / manual create API | Built | Same router |
| Entity and financial-year validation inside the tenant | Built | `validate_entity_and_fy` |
| Meeting type model (Board / AGM / EGM / committee) | Partial | `meeting_type` is free text up to 60 characters; no enumerated set |
| Notice lifecycle | Planned | Only the `meetings.notice_date` column exists |
| Quorum evaluation | Planned | `quorum_required`, `quorum_present`, `quorum_status` are stored as entered |
| Attendance linked to directors / members | Planned | `attendee_reference_type` / `attendee_reference_id` are unvalidated strings |
| Activity history | Partial | Router writes `MEETING_CREATED`, `STATUS_CHANGED`, `ATTENDANCE_RECORDED`, `AGENDA_ITEM_STATUS_CHANGED`; no actor column; rows can also be posted manually |
| Central audit log entry for mutations | Planned | `backend/app/audit/*` are placeholders |
| Permission-code authorization | Planned | Router uses the local `require_admin` role check |
| Pagination on list endpoints | Planned | None (PR-057 report: two medium findings on this router) |
| Meetings Dashboard screen (`#meetings`) | Partial | `frontend/src/pages/meetings/MeetingsDashboardPage.tsx` — wired to the summary endpoint, client-side filters, Create Meeting; no date filter or notice / agenda actions |
| Meeting Details screen (`#meetings/<id>`) | Partial | `frontend/src/pages/meetings/MeetingDetailsPage.tsx` — wired, read-only, no error state |
| Board Meetings screen (`#meetings/board`) | Partial | `frontend/src/pages/meetings/BoardMeetingsPage.tsx` → `frontend/src/pages/meetings/components/MeetingRegister.tsx` — wired list, filters, selected-meeting panel, create, CSV export |
| AGM screen (`#meetings/agm`) | Partial | `frontend/src/pages/meetings/AgmPage.tsx` → `MeetingRegister` with `meetingType="AGM"`; no AGM due date or notice record |
| Frontend API client | Partial | `frontend/src/api/meetings.ts` — six read functions plus `createMeeting` and `updateMeeting`; no attendee, agenda or history mutations |
| Backend tests | Partial | `backend/tests/test_meeting_models.py` (4); `backend/tests/test_meetings_records.py` (3 summary tests) |
| API, tenant-isolation (other routes), authorization and frontend tests | Planned | None exist |

---

## Scope

- Meeting master: type, number, title, date, start and end time, mode, location, virtual link, notes.
- Meeting types: Board meeting, AGM, EGM, committee meeting, other statutory meetings.
- Link to the entity and, optionally, to one of that entity's financial years.
- Notice lifecycle: notice date, notice status, notice document, dispatch and shorter-notice consent.
- Chairperson and quorum (required, present, status).
- Attendance: attendee name, type, reference to the underlying director / member, status, mode of
  attendance, proxy flag and the member represented.
- Agenda items: number, title, description, type, order, status and a reference to a related record.
- Meeting status and an append-only activity history.
- Tenant-scoped REST API, including a summary list for dashboards.
- Meetings Dashboard, Board Meetings, AGM and Meeting Details screens.
- Database migration and tests.

---

## Out of Scope

- Resolutions, minutes drafting, review, approval, signing and versioning — [PR-025](../PR-025-resolutions-minutes/README.md).
- Minutes book and attendance register as statutory registers — [PR-026](../PR-026-statutory-registers/README.md).
- Event filings triggered by a resolution (for example MGT-14) — [PR-020](../PR-020-event-filing/README.md).
- AGM-dependent annual forms (AOC-4, MGT-7) — [PR-019](../PR-019-annual-filing/README.md).
- Reminder scheduling and the compliance calendar — [PR-015](../PR-015-compliance-calendar-reminders/README.md).
- Sending notices by email or other channels — [PR-037](../PR-037-communications/README.md).
- AI drafting of notices and agenda — [PR-043](../PR-043-ai-drafting/README.md).
- Electronic voting, postal ballot and scrutiniser reports.
- Video-conferencing integration (the module stores a link only).

---

## Dependencies

Upstream (must exist before this batch):

| Batch | Why |
| --- | --- |
| [PR-001-foundation](../PR-001-foundation/README.md) | App factory, error body, request ID, database session |
| [PR-002-authentication](../PR-002-authentication/README.md) | Bearer JWT and `get_current_user` |
| [PR-003-tenancy](../PR-003-tenancy/README.md) | `X-Tenant-ID`, `get_tenant_context`, `tenants` table |
| [PR-006-entity-master](../PR-006-entity-master/README.md) | `entities` table referenced by `meetings.entity_id` |
| [PR-012-financial-year](../PR-012-financial-year/README.md) | `entity_financial_years` table referenced by `meetings.financial_year_id`; `fy_label` used by the summary |
| [PR-023-dsc](../PR-023-dsc/README.md) | Previous link in the migration chain (`0023_dsc`) |

Related master data that the target design reads but the code does not yet reference:
[PR-009-directors-kmp](../PR-009-directors-kmp/README.md) (Board attendees, chairperson),
[PR-010-shareholders](../PR-010-shareholders/README.md) (members and proxies at general meetings).

Downstream (rely on this batch):

| Batch | How |
| --- | --- |
| [PR-025-resolutions-minutes](../PR-025-resolutions-minutes/README.md) | `resolutions.meeting_id` (FK, `SET NULL`) and `meeting_minutes.meeting_id` (FK, `CASCADE`); its router serves the `/api/v1/meetings/{meeting_id}/minutes…` routes and the frontend route `#meetings/<id>/minutes`. In turn, `GET /api/v1/meetings/summary` in this module reads `resolutions` and `meeting_minutes` |
| [PR-026-statutory-registers](../PR-026-statutory-registers/README.md) | Minutes book and attendance records (target; no code link today) |
| [PR-019-annual-filing](../PR-019-annual-filing/README.md) | AGM date and status for the annual cycle (target; today `agm_status` is typed by hand there) |
| [PR-053-integration-e2e-hardening](../PR-053-integration-e2e-hardening/README.md) | The audit flow "Meetings -> Resolutions -> Registers" checks that `meetings.py` exists |

---

## As-Built Implementation Map

| Layer | Path |
| --- | --- |
| Models | `backend/app/models/meeting.py`, `meeting_attendee.py`, `meeting_agenda_item.py`, `meeting_history.py` (exported from `backend/app/models/__init__.py`) |
| Migration | `backend/migrations/versions/0024_meetings.py` |
| Schemas | `backend/app/schemas/meetings.py` |
| Router | `backend/app/api/v1/meetings.py` (registered in `backend/app/api/router.py` under `/api/v1`) |
| Service / repository | None — `backend/app/services/meetings/__init__.py` is an empty placeholder |
| Frontend pages | `frontend/src/pages/meetings/MeetingsDashboardPage.tsx`, `MeetingDetailsPage.tsx`, `BoardMeetingsPage.tsx`, `AgmPage.tsx` (all wired); shared `frontend/src/pages/meetings/components/MeetingRegister.tsx` and `meetingShared.tsx` (`CreateMeetingModal`, `MeetingPanel`) |
| Frontend API client | `frontend/src/api/meetings.ts` |
| Routes | `#meetings`, `#meetings/board`, `#meetings/agm`, `#meetings/<id>` in `frontend/src/App.tsx` |
| Sidebar | Group `meetings` in `frontend/src/app/navigation.ts` |
| Tests | `backend/tests/test_meeting_models.py`; `backend/tests/test_meetings_records.py` (three `list_meeting_summaries` tests among PR-025 tests) |
| Generator script | `scripts/P024.ps1` (record of the original batch; the working tree is authoritative and has moved on — the summary endpoint, the two `PATCH` sub-resource routes, the second test file, `BoardMeetingsPage.tsx`, `AgmPage.tsx` and the `components/` folder are not in the script) |

---

## Known Gaps

1. **No notice lifecycle.** The master plan lists "notice lifecycle" for this batch. The code has one
   nullable `notice_date` column: no notice status, notice document, dispatch record, recipient list,
   shorter-notice consent or check of the notice period against the meeting date.
2. **Quorum is not evaluated.** `quorum_required`, `quorum_present` and `quorum_status` are independent
   inputs. The summary endpoint counts present attendees but nothing writes that back or compares it with
   a rule for the meeting type.
3. **Free-text classifications.** `meeting_type`, `mode`, `quorum_status`, `meeting_status`,
   `attendance_status`, `attended_via`, `agenda_type` and agenda `status` accept any string within the
   length limit. There is no enumeration, check constraint or lifecycle transition rule.
4. **No delete or withdrawal.** Attendees and agenda items can be created and updated but not removed;
   creating them writes no history row.
5. **Attendee and agenda references are unvalidated strings.** `attendee_reference_id` and
   `related_reference_id` are `String(120)` with no foreign key and no tenant check.
6. **History is not an audit trail.** `meeting_history` has no actor column, records status changes only,
   and `POST /meetings/{meeting_id}/history` lets an owner or admin insert an arbitrary event. There is no
   central audit-log service.
7. **Role check instead of permissions.** Mutations call a local `require_admin`
   (`owner`, `admin`, `superuser`); reads need only tenant membership. Neither `require_permission`
   (PR-004) nor `require_permission_code` (PR-047) is used, and no meeting permission codes are seeded.
8. **No maker-checker and no lock.** Any admin can move a meeting to any status and edit a concluded meeting.
9. **Unbounded lists.** No list endpoint has pagination or a limit.
10. **`PATCH /meetings/{meeting_id}` accepts `null` for non-nullable columns.** `MeetingUpdate` allows
    `title`, `meeting_date`, `mode`, `quorum_status` and `meeting_status` to be `null`; the handler assigns
    the value and only the database constraint stands in the way, with no 4xx mapping. The attendee and
    agenda `PATCH` handlers do guard against this.
11. **Frontend can only create.** A create-meeting modal exists; there is no edit form, attendance or
    agenda entry, or notice action (`updateMeeting` is declared but unused). Filtering is client-side with
    no date filter. Notice status and "AGM Due" are inferred from `notice_date` and upcoming AGM rows.
    Create Meeting is shown to members who will receive `403`.
12. **Details page lags the design system.** `MeetingDetailsPage` uses antd `Card` / `Descriptions` / `Tag`,
    shows entity and financial-year UUIDs, fetches with `useEffect` rather than `useTenantQuery`, and has no
    error state (PR-058 report: low `ERROR_STATE` on this page; low `RAW_IDENTIFIER` on the dashboard and
    `MeetingRegister`).
13. **No date validation.** `end_at` before `start_at`, or `notice_date` after `meeting_date`, is accepted.
14. **Cascade deletes.** Deleting an entity or tenant removes meeting records and their history.
15. **Tests.** Model construction and the summary endpoint only; no handler, isolation, authorization or
    frontend tests for the other routes and pages.

---

## Mock Screens

| Mock image | Prompt | Implemented by | State |
| --- | --- | --- | --- |
| `specs/mockscreens/08-meetings/8.4 meetings-dashboard.png` | `specs/mockscreens/prompts/08-meetings/meetings-dashboard.md` | `MeetingsDashboardPage.tsx` | Wired; close to the mock layout, notice / agenda actions missing |
| `specs/mockscreens/08-meetings/8.2 board-meetings.png` | `specs/mockscreens/prompts/08-meetings/board-meetings.md` | `BoardMeetingsPage.tsx` / `MeetingRegister.tsx` | Wired; Generate Notice and Record Attendance missing |
| `specs/mockscreens/08-meetings/8.1 agm.png` | `specs/mockscreens/prompts/08-meetings/agm.md` | `AgmPage.tsx` / `MeetingRegister.tsx` | Wired; AGM due date and report linkage missing |

`8.3 draft-minutes.png` and `8.5 resolution-master.png` in the same folder belong to PR-025. There is no
mock image for the Meeting Details screen, and none for dedicated EGM or committee-meeting screens.

---

## Document Index

| File | Content |
| --- | --- |
| [README.md](README.md) | This overview, status, implementation map and gaps |
| [SPEC.md](SPEC.md) | Domain model, statutory orientation, lifecycle values, architecture, platform-rule compliance |
| [REQUIREMENTS.md](REQUIREMENTS.md) | 78 `REQ-MTG-*` requirements with status and evidence |
| [ACCEPTANCE.md](ACCEPTANCE.md) | Acceptance criteria, verification commands, sign-off table |
| [API.md](API.md) | The thirteen routes as declared, bodies, status codes, examples, planned routes |
| [DATABASE.md](DATABASE.md) | Four tables, columns, keys, indexes, values, integrity gaps |
| [FRONTEND.md](FRONTEND.md) | Routes, sidebar, screens, API calls, mock mapping, design-system gaps |
| [BACKEND.md](BACKEND.md) | Models, schemas, every handler and helper, rules enforced, planned items |
| [SECURITY.md](SECURITY.md) | Tenant isolation per query, authorization matrix, PII, threats, gaps |
| [TESTING.md](TESTING.md) | Test inventory, coverage gaps, required tests, commands, smoke script |
| [MIGRATION.md](MIGRATION.md) | Revision `0024_meetings`, objects created, downgrade, chain state |
| [CHECKLIST.md](CHECKLIST.md) | Implementation checklist with statically verified items ticked |

---

## Related Documentation

- [docs/secretarial/meetings.md](../../docs/secretarial/meetings.md)
- [docs/secretarial/notices.md](../../docs/secretarial/notices.md)
- [docs/secretarial/agendas.md](../../docs/secretarial/agendas.md)
- [docs/secretarial/attendance.md](../../docs/secretarial/attendance.md)
- [docs/secretarial/proxy.md](../../docs/secretarial/proxy.md)
- [docs/secretarial/minutes.md](../../docs/secretarial/minutes.md)
- [docs/architecture/multi-tenancy.md](../../docs/architecture/multi-tenancy.md)
- [docs/security/authorization.md](../../docs/security/authorization.md)
- [docs/api/pagination.md](../../docs/api/pagination.md)
- [DESIGN.md](../../DESIGN.md) — look and feel for the screens
- [SECURITY.md](../../SECURITY.md) — platform security behaviour and known gaps
