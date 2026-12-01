# PR-024-meetings — FRONTEND.md

## 1. Purpose

This document describes the frontend of **PR-024 — Meetings**: the hash routes and sidebar entries, each
screen as built (wired to the API or a `PendingScreen` placeholder), the API client functions, state and
caching, the loading / empty / error behaviour, the mapping to the mock screens, and the gaps against the
target design in root [DESIGN.md](../../DESIGN.md).

It is a static reading of the source on 2026-10-03. No page was rendered in this review. The meetings pages
were reworked in the working tree on the review date (new `components/` folder, summary endpoint and
create call); this document describes that working-tree state.

---

## 2. Routes and Navigation

Routing is hash-based and resolved by `resolvePage(hash)` in `frontend/src/App.tsx` (static routes first,
then regex patterns built from `const ID = '([0-9a-fA-F-]+)'`; unknown hashes fall back to `DashboardPage`).

| Hash | Table in `App.tsx` | Component | State |
| --- | --- | --- | --- |
| `#meetings` | `staticRoutes` | `MeetingsDashboardPage` | Wired (summary list, create) |
| `#meetings/board` | `staticRoutes` | `BoardMeetingsPage` → `MeetingRegister meetingType="BOARD"` | Wired (summary list, create) |
| `#meetings/agm` | `staticRoutes` | `AgmPage` → `MeetingRegister meetingType="AGM"` | Wired (summary list, create) |
| `#meetings/<id>` | `patternRoutes`, `^#meetings\/${ID}$` | `MeetingDetailsPage meetingId={id}` | Wired, read-only |
| `#meetings/<id>/minutes` | `patternRoutes`, `^#meetings\/${ID}\/minutes$` | `MeetingMinutesPage` (PR-025) | See PR-025 |

Static routes are matched before patterns, so `#meetings/board` and `#meetings/agm` never reach the id
pattern. All routes render inside `ProtectedRoute` and `AppLayout`.

Sidebar (`frontend/src/app/navigation.ts`), group key `meetings`, label "Meetings", icon `Handshake`
(lucide-react), hash `#meetings`:

| Child label | Hash | Owner |
| --- | --- | --- |
| Meetings Dashboard | `#meetings` | PR-024 |
| Board Meetings | `#meetings/board` | PR-024 |
| AGM | `#meetings/agm` | PR-024 |
| Resolution Master | `#resolutions` | PR-025 |

There is no sidebar entry or register screen for EGM or committee meetings; those types can be created from
the dashboard modal and appear as rows on the dashboard only.

---

## 3. API Client (`frontend/src/api/meetings.ts`)

Types: `Meeting`, `MeetingAttendee`, `MeetingAgendaItem`, `MeetingHistory` (mirroring the `*Read` schemas),
`MeetingSummary` (`Meeting` plus the `MeetingSummaryRead` roll-up fields) and `MeetingPayload`.

| Function | Request | Used by |
| --- | --- | --- |
| `listMeetings(params?)` | `GET /api/v1/meetings` | Not called by any meetings page |
| `getMeeting(meetingId)` | `GET /api/v1/meetings/{id}` | `MeetingDetailsPage` |
| `listMeetingAttendees(meetingId)` | `GET /api/v1/meetings/{id}/attendees` | `MeetingDetailsPage`, `MeetingPanel` |
| `listMeetingAgenda(meetingId)` | `GET /api/v1/meetings/{id}/agenda` | `MeetingDetailsPage`, `MeetingPanel` |
| `listMeetingHistory(meetingId)` | `GET /api/v1/meetings/{id}/history` | `MeetingDetailsPage` |
| `listMeetingSummaries(params?)` | `GET /api/v1/meetings/summary` | `MeetingsDashboardPage` (no params), `MeetingRegister` (`meeting_type`) |
| `createMeeting(payload)` | `POST /api/v1/meetings` | `CreateMeetingModal` |
| `updateMeeting(meetingId, payload)` | `PATCH /api/v1/meetings/{id}` | Declared; not called by any page |

All calls go through `apiClient` in `frontend/src/api/client.ts`, which adds `Authorization` and
`X-Tenant-ID` from the auth and tenant stores and refreshes the token once on `401`.

Not present in the client: the attendee and agenda `POST` / `PATCH` routes and `POST …/history`. The
frontend can create a meeting but cannot edit one, add agenda items or attendees, or record attendance.

The pages also call `listEntities` (`frontend/src/api/entities.ts`), `listResolutions`
(`frontend/src/api/resolutions.ts`, PR-025) and, on the dashboard, `listComplianceItems`
(`frontend/src/api/compliance.ts`).

---

## 4. Screens

### 4.1 Meetings Dashboard — `frontend/src/pages/meetings/MeetingsDashboardPage.tsx`

**Wired.** Uses `Page` (title "Meetings Dashboard") with actions Create Meeting (opens `CreateMeetingModal`),
Board Meetings, AGM and Resolutions.

Data (all through `useTenantQuery`): `listMeetingSummaries()` (key `['meetings', 'summary']`),
`listResolutions()`, `listComplianceItems()`, `listEntities()`. Filtering is client-side over the loaded
summaries: Entity, Meeting Type (`MEETING_TYPES`), Status (distinct `meeting_status` values in the data)
and a free-text search over title, meeting number and entity name. There is no date filter.

Renders:

- `StatGrid` of four `StatCard`s: Upcoming Meetings (upcoming within 30 days), AGM Due (upcoming rows of
  type `AGM` — not derived from `entity_financial_years.agm_due_date`), Minutes Pending (`minutesPending`),
  Notices Pending (upcoming rows with no `notice_date`).
- `DonutChart` "Meeting Type Distribution", a recharts bar chart "Meeting Status", and a list
  "Upcoming Meetings (Next 30 Days)" that shows a "Notice Pending" tag when `notice_date` is empty.
- A tabbed table (Upcoming / Recent / Minutes Pending, page size 8) with Meeting Type, Company, Date,
  Venue / Mode, Agenda Items, Attendance (`present_count / attendee_count`), Minutes (`minutesLabel`) and
  Status; the type cell is a `LinkButton` to `#meetings/<id>`.
- `MiniCalendar` with markers for meeting dates and a list of the month's meetings.
- "Minutes Awaiting Approval" (links to `#meetings/<id>/minutes`), "Recent Resolutions" (from PR-025) and
  "Compliance Triggers" (open compliance items whose `form_code` matches `/^(AOC|MGT|DIR-12|ADT|MGT-14)/i`,
  a hard-coded pattern in the page).

"Upcoming" (`isUpcoming` in `components/meetingShared.tsx`) means `meeting_status` is not `COMPLETED`,
`CLOSED` or `CANCELLED` and `meeting_date` is today or later.

### 4.2 Board Meetings and AGM — `BoardMeetingsPage.tsx`, `AgmPage.tsx`

**Wired.** Each page is a thin wrapper around `components/MeetingRegister.tsx` with
`meetingType="BOARD"` or `"AGM"`. `MeetingRegister` renders:

- `Page` with breadcrumbs Meetings › title and actions "Create Board Meeting" / "Create AGM" (opens
  `CreateMeetingModal` with the type fixed), "Open Annual Filing" (AGM only, navigates to
  `#annual-filings`) and Export (CSV through `downloadCsv` in `frontend/src/utils/csv.ts`).
- Four `StatCard`s: Upcoming, Completed (`COMPLETED` or `CLOSED`), Minutes Pending, and either Total
  Meetings (Board) or Resolutions Needing Filing (AGM, sum of `filing_resolution_count`).
- `FilterBar`: Company, Financial Year (distinct `financial_year_label`), Status, search — all client-side
  over `listMeetingSummaries({ meeting_type })`.
- A table (page size 10, radio row selection) with Meeting No., Company, CIN (AGM only), Financial Year,
  Date, Venue / Mode, Chairperson, Quorum, Agenda Items, Attendance, Proxy (AGM only), Notice ("Issued"
  when `notice_date` is set, otherwise "Not Issued"), Minutes, Status and Filings Triggered.
- `MeetingPanel` for the selected row: key-value details, agenda items (`listMeetingAgenda`), attendance
  (`listMeetingAttendees`), resolutions of the meeting (`listResolutions({ meeting_id })`), and buttons
  Open Meeting (`#meetings/<id>`) and Draft / Open Minutes (`#meetings/<id>/minutes`).

"Notice Issued" is inferred from the presence of `notice_date`; there is no notice record behind it.

### 4.3 Create Meeting modal — `components/meetingShared.tsx` (`CreateMeetingModal`)

antd `Form` with Company (required), Meeting Type (required; `BOARD`, `AGM`, `EGM`, `COMMITTEE`), Title
(required), Meeting Number, Meeting Date (required), Start Time, Mode (`PHYSICAL`, `VIDEO_CONFERENCE`,
`HYBRID`), Venue, Chairperson, Quorum Required (min 1), Notice Date. It calls `createMeeting` with
`meeting_status: 'SCHEDULED'`, shows a success or error message, invalidates every query under `['tenant']`
and navigates to `#meetings/<new id>`. The type and mode lists are UI constants, not server configuration;
the server accepts any string for both.

### 4.4 Meeting Details — `frontend/src/pages/meetings/MeetingDetailsPage.tsx`

**Wired, read-only.** Props: `meetingId`. On mount and when `meetingId` changes, four requests run in
parallel from a `useEffect` (`getMeeting`, `listMeetingAttendees`, `listMeetingAgenda`,
`listMeetingHistory`), each stored in its own `useState`. It does not use `useTenantQuery`.

Renders, once the meeting has loaded, inside `Page` (title = meeting title, breadcrumbs Meetings › title):

- Four antd `Tag`s: `meeting_type` (blue), `mode`, `quorum_status` (green when `MET`, gold otherwise),
  `meeting_status` (green when `COMPLETED`, blue otherwise).
- Card "Meeting Details": antd `Descriptions` with Entity (`entity_id`, raw UUID), Financial Year
  (`financial_year_id`, raw UUID), Meeting Number, Date, Start, End, Location, Notice Date, Chairperson,
  Quorum Required, Quorum Present. `virtual_link` and `notes` are not shown.
- Card "Agenda": No., Agenda Item, Type, Status. `description` is not shown.
- Card "Attendance": Name, Type, Via, Proxy (Yes / No), Proxy For, Status.
- Card "Activity History" (page size 8): Event, From, To, Event At, Notes. `event_at` is null on
  router-written rows; the response has no `created_at` to show instead.

Actions: none. There is no edit, attendance entry or link to `#meetings/<id>/minutes` on this page (the
`MeetingPanel` on the register screens provides the minutes link).

---

## 5. State and Caching

- The dashboard, `MeetingRegister`, `MeetingPanel` and `CreateMeetingModal` fetch through `useTenantQuery`
  (`frontend/src/hooks/useTenantQuery.ts`), whose key is `['tenant', tenantId, ...key]`, so cached rows are
  per organisation and nothing is fetched until a tenant is selected.
- After a create, `CreateMeetingModal` invalidates `['tenant']`, which refetches every tenant query.
- `MeetingDetailsPage` still holds data in component `useState` with `useEffect`; it is not tenant-keyed and
  does not refetch on organisation switch until it remounts.
- No store in `frontend/src/store/` holds meeting state. Filters and the selected register row are local
  state and are not reflected in the URL.

---

## 6. Loading, Empty and Error States as Built

| Screen | Loading | Empty | Error |
| --- | --- | --- | --- |
| Dashboard | `QueryState` skeleton on the charts and tables; stat cards show `-` | "No meetings", "No minutes pending", "No resolutions yet", "No open meeting-related filings", "No meetings this month" | `QueryState` retryable alert on charts and tables |
| Board Meetings / AGM | `QueryState` skeleton; stat cards show `-` | "No Board Meeting recorded yet" / "No AGM recorded yet", or "No meetings match these filters" | `QueryState` retryable alert |
| Details | antd `Skeleton` until `getMeeting` resolves | Empty antd tables | None; a failed `getMeeting` leaves the skeleton showing indefinitely and rejections are unhandled |

The committed PR-058 report (`docs/audits/pr058-frontend-ux-accessibility.md`) lists, for this module,
`RAW_IDENTIFIER` (evidence `{row.id}`) on `MeetingsDashboardPage.tsx` and `components/MeetingRegister.tsx`,
and `ERROR_STATE` on `MeetingDetailsPage.tsx`, all low. The report is regenerated; re-read it before quoting.

---

## 7. Permission-Aware UI as Built

None. `frontend/src/app/permissions.ts` is a placeholder. The Create Meeting buttons are shown to every
tenant member; a `member` who submits receives `403` from the server and the modal shows "Could not create
the meeting. Check your permissions and try again." The target is to hide or disable the action for users
without the meeting-management permission (see [SECURITY.md](SECURITY.md) section 4).

---

## 8. Mapping to Mock Screens

| Mock | Prompt | Archetype (`DESIGN.md`) | Built screen | Remaining gap |
| --- | --- | --- | --- | --- |
| `specs/mockscreens/08-meetings/8.4 meetings-dashboard.png` | `specs/mockscreens/prompts/08-meetings/meetings-dashboard.md` | Dashboard | `MeetingsDashboardPage` | Cards, type distribution, status chart, calendar and Create Meeting exist. Missing: date filter, Prepare Notice / Prepare Agenda actions, notice and agenda-ready statuses backed by data |
| `specs/mockscreens/08-meetings/8.2 board-meetings.png` | `specs/mockscreens/prompts/08-meetings/board-meetings.md` | List + detail | `BoardMeetingsPage` / `MeetingRegister` | List, filters, stats and selected-meeting panel exist. Missing: date filter, Generate Notice, Record Attendance; notice status is inferred from `notice_date` |
| `specs/mockscreens/08-meetings/8.1 agm.png` | `specs/mockscreens/prompts/08-meetings/agm.md` | List + detail | `AgmPage` / `MeetingRegister` | Proxy count, CIN, filings triggered and Open Annual Filing exist. Missing: AGM due date, financial statements / auditor / directors report linkage, Generate Notice, Record Attendance |
| (none) | (none) | Record | `MeetingDetailsPage` | No mock; the page still uses antd `Card` / `Descriptions` / `Tag` rather than `SectionCard`, `KeyValueGrid` and `StatusTag` |

`8.3 draft-minutes.png` and `8.5 resolution-master.png` in the same folder are PR-025 screens.

---

## 9. Design-System Usage

Root [DESIGN.md](../../DESIGN.md) is the source of truth; shared primitives live in
`frontend/src/components/ui/`.

| Screen | Primitives used |
| --- | --- |
| Dashboard | `Page`, `StatGrid` / `StatCard`, `FilterBar` / `FilterField`, `SectionCard`, `CardLink`, `DonutChart`, `MiniCalendar`, `QueryState`, `StatusTag`, `LinkButton`; chart colours from `chartColors` in `frontend/src/app/theme.ts` |
| Board Meetings / AGM | `Page` with breadcrumbs, `StatGrid` / `StatCard`, `FilterBar`, `SectionCard`, `QueryState`, `StatusTag`, `LinkButton`, `KeyValueGrid`, `CardLink` |
| Details | `Page` with breadcrumbs only; content uses antd `Card`, `Descriptions`, `Tag` with ad-hoc colours (`gold` for anything not `MET`, `blue` for anything not `COMPLETED`) |

---

## 10. Accessibility and Responsive Notes

- Row navigation uses `LinkButton` with visible text; status is conveyed by tag text as well as colour.
- Wide tables are wrapped in `pr-table-wrap`; the dashboard uses `pr-cols-3` and `pr-with-rail` layout
  classes from `frontend/src/styles/global.css`. The rail sets an inline `gridTemplateColumns` of
  `minmax(0, 1fr) 360px`; behaviour at phone width was not observed in this review.
- The details page loading skeleton has no `aria-live` announcement.

---

## 11. Gaps Against Target

1. No edit-meeting form, agenda entry, attendee entry, attendance recording or notice action;
   `updateMeeting` is declared but unused.
2. No date filter on any screen; all filtering is client-side over an unpaginated list.
3. `MeetingDetailsPage` shows raw entity and financial-year UUIDs, has no error state, does not use
   `useTenantQuery`, and does not use the design-system primitives.
4. Notice status and "AGM Due" are inferred (from `notice_date` and upcoming AGM rows), not backed by a
   notice record or by the financial year's AGM due date.
5. Meeting types, modes and the compliance-trigger form pattern are UI constants; the target is server-side
   configuration.
6. Create Meeting is shown to users who cannot perform it.
7. `virtual_link`, `notes` and agenda `description` are not displayed; history cannot show when an event
   happened because the API returns no `created_at`.
8. No EGM or committee register screen.
9. No frontend tests for any meetings page or component.

---

## 12. Related Documents

- [API.md](API.md) — the routes behind each call
- [../../DESIGN.md](../../DESIGN.md) — tokens, components, archetypes
- [../../docs/architecture/frontend-architecture.md](../../docs/architecture/frontend-architecture.md)
- [../PR-058-frontend-ux-accessibility/README.md](../PR-058-frontend-ux-accessibility/README.md) — UX audit findings
