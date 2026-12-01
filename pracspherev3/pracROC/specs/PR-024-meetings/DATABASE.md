# PR-024-meetings — DATABASE.md

## 1. Purpose

This document describes the database schema owned by **PR-024 — Meetings**: the tables, columns, keys,
indexes and defaults as they are declared in the SQLAlchemy models and in migration `0024_meetings`, the
status values the code uses, and the integrity gaps between that schema and the target design.

It is a static reading of the source on 2026-10-03. No migration was applied and no database was inspected.

---

## 2. Tables

| Table | Model | Purpose |
| --- | --- | --- |
| `meetings` | `Meeting` in `backend/app/models/meeting.py` | One row per meeting of an entity |
| `meeting_attendees` | `MeetingAttendee` in `backend/app/models/meeting_attendee.py` | People invited to or present at a meeting, including proxies |
| `meeting_agenda_items` | `MeetingAgendaItem` in `backend/app/models/meeting_agenda_item.py` | Items of business on the agenda |
| `meeting_history` | `MeetingHistory` in `backend/app/models/meeting_history.py` | Activity events for a meeting |

All four models inherit `TimestampMixin` from `backend/app/models/base.py`, which adds `created_at` and
`updated_at`, and all four are exported from `backend/app/models/__init__.py`.

All tables are created by `backend/migrations/versions/0024_meetings.py`. No later migration alters them.

---

## 3. `meetings`

| Column | Type | Null | Default / Notes |
| --- | --- | --- | --- |
| `id` | `UUID` | No | Primary key. Python default `uuid.uuid4`; no server default |
| `tenant_id` | `UUID` | No | FK `tenants.id`, `ondelete="CASCADE"`; indexed |
| `entity_id` | `UUID` | No | FK `entities.id`, `ondelete="CASCADE"`; indexed |
| `financial_year_id` | `UUID` | Yes | FK `entity_financial_years.id`, `ondelete="SET NULL"`; indexed |
| `meeting_type` | `String(60)` | No | Free text, upper-cased by the router. No default |
| `meeting_number` | `String(60)` | Yes | Free text; not unique |
| `title` | `String(240)` | No | |
| `meeting_date` | `Date` | No | |
| `start_at` | `DateTime(timezone=True)` | Yes | |
| `end_at` | `DateTime(timezone=True)` | Yes | Not compared with `start_at` |
| `mode` | `String(40)` | No | Model default and server default `PHYSICAL` |
| `location` | `String(320)` | Yes | |
| `virtual_link` | `String(500)` | Yes | Stored as text; not validated as a URL |
| `notice_date` | `Date` | Yes | The only notice-related column |
| `chairperson_name` | `String(240)` | Yes | Free text; not a reference to a director |
| `quorum_required` | `Integer` | Yes | Entered by the user |
| `quorum_present` | `Integer` | Yes | Entered by the user; not derived from attendees |
| `quorum_status` | `String(40)` | No | Model default and server default `PENDING` |
| `meeting_status` | `String(40)` | No | Model default and server default `SCHEDULED` |
| `notes` | `Text` | Yes | |
| `created_at` | `DateTime(timezone=True)` | No | Python default `datetime.utcnow`; no server default |
| `updated_at` | `DateTime(timezone=True)` | No | Python default and `onupdate` `datetime.utcnow`; no server default |

---

## 4. `meeting_attendees`

| Column | Type | Null | Default / Notes |
| --- | --- | --- | --- |
| `id` | `UUID` | No | Primary key. Python default `uuid.uuid4` |
| `tenant_id` | `UUID` | No | FK `tenants.id`, `ondelete="CASCADE"`; indexed |
| `meeting_id` | `UUID` | No | FK `meetings.id`, `ondelete="CASCADE"`; indexed |
| `attendee_name` | `String(240)` | No | |
| `attendee_type` | `String(80)` | No | Free text, upper-cased by the router (the test uses `DIRECTOR`) |
| `attendee_reference_type` | `String(80)` | Yes | Free text label of the referenced record type |
| `attendee_reference_id` | `String(120)` | Yes | Free text; no foreign key |
| `attendance_status` | `String(40)` | No | Model default and server default `INVITED` |
| `attended_via` | `String(40)` | Yes | Free text, upper-cased by the router |
| `is_proxy` | `Boolean` | No | Model default `False`; server default `false` |
| `proxy_for_name` | `String(240)` | Yes | Name of the member represented |
| `created_at` | `DateTime(timezone=True)` | No | As in section 3 |
| `updated_at` | `DateTime(timezone=True)` | No | As in section 3 |

---

## 5. `meeting_agenda_items`

| Column | Type | Null | Default / Notes |
| --- | --- | --- | --- |
| `id` | `UUID` | No | Primary key. Python default `uuid.uuid4` |
| `tenant_id` | `UUID` | No | FK `tenants.id`, `ondelete="CASCADE"`; indexed |
| `meeting_id` | `UUID` | No | FK `meetings.id`, `ondelete="CASCADE"`; indexed |
| `item_number` | `String(40)` | Yes | Display number such as `1` or `3(a)` |
| `title` | `String(300)` | No | |
| `description` | `Text` | Yes | |
| `agenda_type` | `String(80)` | No | Model default and server default `GENERAL` |
| `sort_order` | `Integer` | No | Model default `0`; server default `0`. The list endpoint orders by this column |
| `status` | `String(40)` | No | Model default and server default `PENDING` |
| `related_reference_type` | `String(80)` | Yes | Free text label of a related record type |
| `related_reference_id` | `String(120)` | Yes | Free text; no foreign key |
| `created_at` | `DateTime(timezone=True)` | No | As in section 3 |
| `updated_at` | `DateTime(timezone=True)` | No | As in section 3 |

---

## 6. `meeting_history`

| Column | Type | Null | Default / Notes |
| --- | --- | --- | --- |
| `id` | `UUID` | No | Primary key. Python default `uuid.uuid4` |
| `tenant_id` | `UUID` | No | FK `tenants.id`, `ondelete="CASCADE"`; indexed |
| `meeting_id` | `UUID` | No | FK `meetings.id`, `ondelete="CASCADE"`; indexed |
| `event_type` | `String(80)` | No | See section 9 |
| `from_status` | `String(40)` | Yes | |
| `to_status` | `String(40)` | Yes | |
| `event_at` | `DateTime(timezone=True)` | Yes | Set only by the manual `POST …/history` endpoint; router-generated events leave it null |
| `notes` | `Text` | Yes | Router-generated attendance and agenda events put the attendee name or agenda title here |
| `created_at` | `DateTime(timezone=True)` | No | The history list is ordered by this column, newest first |
| `updated_at` | `DateTime(timezone=True)` | No | Present because of `TimestampMixin`; no code updates a history row |

There is no column for the acting user.

---

## 7. Keys, Constraints and Indexes

Primary keys: `id` on each table.

Foreign keys:

| Table | Column | References | `ondelete` |
| --- | --- | --- | --- |
| `meetings` | `tenant_id` | `tenants.id` | `CASCADE` |
| `meetings` | `entity_id` | `entities.id` | `CASCADE` |
| `meetings` | `financial_year_id` | `entity_financial_years.id` | `SET NULL` |
| `meeting_attendees` | `tenant_id` | `tenants.id` | `CASCADE` |
| `meeting_attendees` | `meeting_id` | `meetings.id` | `CASCADE` |
| `meeting_agenda_items` | `tenant_id` | `tenants.id` | `CASCADE` |
| `meeting_agenda_items` | `meeting_id` | `meetings.id` | `CASCADE` |
| `meeting_history` | `tenant_id` | `tenants.id` | `CASCADE` |
| `meeting_history` | `meeting_id` | `meetings.id` | `CASCADE` |

The migration declares the primary keys and foreign keys without names. `backend/migrations/env.py`
passes `Base.metadata` as `target_metadata`, whose naming convention in `backend/app/models/base.py` is
`pk_%(table_name)s` and `fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s`; the resulting
constraint names (for example `pk_meetings`, `fk_meetings_entity_id_entities`) were not confirmed against a
database in this review.

Indexes, created explicitly by name in the migration:

| Index | Table | Columns |
| --- | --- | --- |
| `ix_meetings_tenant_id` | `meetings` | `tenant_id` |
| `ix_meetings_entity_id` | `meetings` | `entity_id` |
| `ix_meetings_financial_year_id` | `meetings` | `financial_year_id` |
| `ix_meeting_attendees_tenant_id` | `meeting_attendees` | `tenant_id` |
| `ix_meeting_attendees_meeting_id` | `meeting_attendees` | `meeting_id` |
| `ix_meeting_agenda_items_tenant_id` | `meeting_agenda_items` | `tenant_id` |
| `ix_meeting_agenda_items_meeting_id` | `meeting_agenda_items` | `meeting_id` |
| `ix_meeting_history_tenant_id` | `meeting_history` | `tenant_id` |
| `ix_meeting_history_meeting_id` | `meeting_history` | `meeting_id` |

Unique constraints: none. Check constraints: none.

Tables in other batches that reference `meetings.id`:

| Table | Column | `ondelete` | Created by |
| --- | --- | --- | --- |
| `resolutions` | `meeting_id` (nullable) | `SET NULL` | `0025_resolutions_minutes` (PR-025) |
| `meeting_minutes` | `meeting_id` | `CASCADE` | `0025_resolutions_minutes` (PR-025) |
| `meeting_minutes_versions` | `meeting_id` | `CASCADE` | `0052_meetings_records` |
| `meeting_minutes_comments` | `meeting_id` | `CASCADE` | `0052_meetings_records` |

---

## 8. Tenant Isolation

Every table carries a non-null, indexed `tenant_id` with a foreign key to `tenants.id`. The router filters
every query by `tenant_id` (see [SECURITY.md](SECURITY.md)).

The database itself does not tie a child row's tenant to its parent's tenant: `meeting_attendees.tenant_id`
and `meeting_attendees.meeting_id` are independent foreign keys, and `meetings.entity_id` is not
constrained to an entity of the same tenant. Consistency relies on the router, which always copies
`context.tenant.id` and checks the entity and financial year inside the tenant before insert.

PostgreSQL row-level security is not used.

---

## 9. Status and Classification Values

No column in this batch is an enum type or has a check constraint. The values below are the ones that
appear in the code; any other string within the length limit is accepted and stored upper-cased.

| Column | Values found in code | Where |
| --- | --- | --- |
| `meetings.meeting_type` | `BOARD`; `AGM`, `EGM`, `COMMITTEE` | `BOARD` in `backend/tests/test_meeting_models.py`, `test_meetings_records.py`; all four in the frontend `MEETING_TYPES` constant (`frontend/src/pages/meetings/components/meetingShared.tsx`) |
| `meetings.mode` | `PHYSICAL` (default); `VIDEO_CONFERENCE`, `HYBRID` | Default in model, migration, schema; the others are create-modal options in the frontend |
| `meetings.quorum_status` | `PENDING` (default); `MET` | Default in model; `MET` is tested for by `MeetingDetailsPage` |
| `meetings.meeting_status` | `SCHEDULED` (default); `COMPLETED`, `CLOSED`, `CANCELLED` | Default in model; the others are treated as concluded by `isUpcoming` in the frontend |
| `meeting_attendees.attendance_status` | `INVITED` (default); `PRESENT`, `ATTENDED` | `PRESENT_ATTENDANCE_STATUSES` in the router counts the last two as present; the test also uses `ABSENT` |
| `meeting_attendees.attendee_type` | `DIRECTOR` | `backend/tests/test_meeting_models.py` |
| `meeting_agenda_items.agenda_type` | `GENERAL` (default) | Model, migration, schema |
| `meeting_agenda_items.status` | `PENDING` (default) | Model, migration, schema |
| `meeting_history.event_type` | `MEETING_CREATED`, `STATUS_CHANGED`, `ATTENDANCE_RECORDED`, `AGENDA_ITEM_STATUS_CHANGED` | Written by the router; the manual endpoint accepts any string |

Target: the permitted meeting types (`BOARD`, `AGM`, `EGM`, `COMMITTEE`, …), modes, lifecycle statuses and
transitions are defined once on the server and enforced by validation; the type list is configuration,
not UI code. Status: `Planned`.

---

## 10. History Table

`meeting_history` is the only history record in this batch. It is written by the router in four cases
(meeting created, meeting status changed, attendee status changed, agenda item status changed) and can
also be written directly through `POST /api/v1/meetings/{meeting_id}/history`.

It is not a field-level audit log: changes to dates, venue, quorum figures, chairperson or notice date
produce no row, and the acting user is not recorded.

---

## 11. Integrity Gaps

1. No unique constraint prevents two meetings of the same entity sharing a `meeting_number` and type.
2. No check constraint on `quorum_required` / `quorum_present` (the schema enforces `>= 0` on the API only).
3. No check that `end_at >= start_at` or that `notice_date <= meeting_date`.
4. Classification and status columns are free text (section 9).
5. `attendee_reference_id` and `related_reference_id` are strings with no foreign key, so a referenced
   director, member, resolution or document can be absent or belong to another tenant.
6. `chairperson_name` is free text rather than a reference to an attendee or director.
7. Child tables do not enforce that their `tenant_id` equals the parent meeting's `tenant_id` (section 8).
8. `meeting_history` has no actor column and no protection against update or delete at the database level.
9. Only single-column indexes exist. The list query filters by `tenant_id` and orders by `meeting_date`
   descending; there is no composite index such as `(tenant_id, meeting_date)` or `(tenant_id, entity_id)`.
10. Timestamps rely on the Python default `datetime.utcnow` (a naive value written to a timezone-aware
    column) and have no server default, so rows inserted outside the ORM must supply them.
11. There are no notice tables or columns beyond `notice_date` (no notice status, document, dispatch log).

---

## 12. Retention and Immutability

- There is no delete endpoint for meetings, attendees, agenda items or history rows. Rows are removed only
  by foreign-key cascade when the tenant or the entity is deleted.
- Because `meetings.entity_id` cascades, deleting an entity deletes its meetings and, through further
  cascades, their attendees, agenda, history and minutes. The target is a permanent compliance history;
  hard deletion of an entity with meetings should be blocked or replaced by archival. Status: `Planned`.
- Meeting, attendee and agenda rows are updated in place. A meeting whose status marks it as held is still
  editable. The target is that the record of a concluded meeting is locked and later corrections are
  recorded as history. Status: `Planned`.
- Notices, attendance sheets and proxy forms are evidence documents. This batch stores none; when they are
  added they must be immutable, versioned documents under PR-013. Status: `Planned`.

---

## 13. Related Documents

- [MIGRATION.md](MIGRATION.md) — revision `0024_meetings`
- [BACKEND.md](BACKEND.md) — how the router reads and writes these tables
- [../PR-025-resolutions-minutes/README.md](../PR-025-resolutions-minutes/README.md) — tables that reference `meetings`
- [../../docs/database/tenancy.md](../../docs/database/tenancy.md)
