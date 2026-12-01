# PR-020-event-filing — FRONTEND.md

## 1. Purpose

This document describes the frontend of **PR-020 — Event-Based Filings**: the routes, the two screens as they exist, the API calls they make, and the gap between them and the mock screen `6.3 event-based-filing`.

It reflects a static review of the working tree on 2026-10-03. The application was not started and nothing was type-checked or built.

---

## 2. Routes and Navigation

Routing is hash-based (`frontend/src/App.tsx`); there is no React Router route table.

| Hash | Declared in | Page component |
| --- | --- | --- |
| `#event-filings` | `staticRoutes` | `EventFilingDashboardPage` |
| `#event-filings/<id>` | `patternRoutes`, pattern `^#event-filings\/([0-9a-fA-F-]+)$` (built from the shared `ID` fragment) | `EventFilingWorkspacePage` with `workspaceId={id}` |

Both render inside `ProtectedRoute` → `AuthBootstrap` → `AppLayout`.

Sidebar (`frontend/src/app/navigation.ts`): group key `mca`, label "MCA / ROC", child `{ label: 'Event Based Filing', hash: '#event-filings' }`. `resolveActiveNav()` picks the longest matching child or group prefix, so `#event-filings/<id>` keeps "Event Based Filing" highlighted.

Other entry points:

- The main dashboard's "New Filing" dropdown (`frontend/src/pages/dashboard/DashboardPage.tsx`) has an item "Event Based Filing" that navigates to `#event-filings`.
- The MCA / ROC dashboard (`frontend/src/pages/mca/McaRocDashboardPage.tsx`) has an "Event Filing" button and an "Event-Based Filings" module tile that read `listEventFilingTracking()` for a workspace count.
- The directors appointment workflow (`frontend/src/pages/directors/AppointmentWorkflowPage.tsx`) and the PAS-3 workspace (`frontend/src/pages/share-capital/Pas3WorkspacePage.tsx`) create event filing workspaces through this API and link to `#event-filings/<id>`.

There is no separate route for creating or editing an event; creation happens in a modal on the dashboard.

---

## 3. Screens

Screens the batch names:

- Event Filing Dashboard
- Event Filing Workspace

Neither renders the `PendingScreen` placeholder. Both are wired to the API. The dashboard can create a workspace; the workspace page is read-only.

### 3.1 Event Filing Dashboard — `frontend/src/pages/event-filing/EventFilingDashboardPage.tsx`

| Aspect | As built |
| --- | --- |
| Data | `useTenantQuery(['event-filings', 'tracking'], listEventFilingTracking)` and `useTenantQuery(['entities'], () => listEntities())` (entity names for the Company column and pickers) |
| Header | `Page` with title "Event Based Filing", a subtitle, breadcrumbs "MCA / ROC" → "Event Based Filings" |
| Header actions | "Create Event" (opens the modal), "Prepare Form" (`navigate('#mca/forms')`), "Upload Documents" (`navigate('#documents')`) |
| Stat cards | `StatGrid` of five `StatCard`s: Open Events (workspace status not in the closed set `FILED`, `COMPLETED`, `APPROVED`, `CANCELLED`), Due Soon (open, due within `DUE_SOON_DAYS` = 15 from `frontend/src/utils/compliance.ts`), Overdue (open and past `filing_due_date`), Ready to File (`readiness_status` `READY` and open), Next Due Event (earliest open due date) |
| Filters | `FilterBar` with Entity, Event Type, Form, Status selects and a free-text search. All filtering is done in the browser over the tracking rows; options are built from the distinct values present |
| Panels | "Event Filing Progress by Event Type" (average checklist completion per `event_type`) and "Event Status Distribution" (count per `workspace_status`, coloured through `statusTone()`) |
| Table | "Event Based Filing Tracking (n events)", antd `Table` inside `QueryState`, client-side pagination `pageSize: 10`, `hideOnSinglePage` |
| Columns | Event Type (`LinkButton` → `navigate('#event-filings/<id>')`), Company (entity `legal_name`), Event Date, Triggered Form, Statutory Due Date (red when overdue, plus `formatDueIn()` while open), Checklist (`completed/total done`), Status (`StatusTag`; shows `OVERDUE` when overdue, otherwise `workspace_status`), Filing Readiness (progress bar of checklist completion — not the stored `readiness_status`) |
| Export | "Export" button writes `event-filings.csv` through `downloadCsv()` (`frontend/src/utils/csv.ts`) from the filtered rows |
| Create modal | Fields: Company (required), Event Type (required, at least 2 non-blank characters; converted to `UPPER_SNAKE_CASE`), Category (select: `CORPORATE_EVENT` default, `DIRECTOR_CHANGE`, `SHARE_CAPITAL`, `CHARGE`, `AUDITOR`, `OTHER`), Event Date (required), Filing Due Date (optional), Form (upper-cased; hint "e.g. DIR-12"), Notes. Calls `createEventFiling()`; on success shows a message, invalidates every `['tenant', …]` query and navigates to the new workspace; on failure shows "Could not create the event. Check your permissions and try again." |

The due date and form code are typed by the user; nothing proposes them from compliance rules or form definitions.

### 3.2 Event Filing Workspace — `frontend/src/pages/event-filing/EventFilingWorkspacePage.tsx`

| Aspect | As built |
| --- | --- |
| Props | `workspaceId: string` |
| Data | `getEventFiling()`, `listEventFilingChecklist()`, `listEventFilingHistory()` fired together in one `useEffect` keyed on `workspaceId`, results kept in `useState` (no TanStack Query) |
| Header | `Page` with title = `event_type` and breadcrumbs "MCA / ROC" → "Event Based Filings" → `event_type`; tags for `event_category`, `readiness_status` (green when `READY`, otherwise red) and `workspace_status` |
| Event Context card | antd `Descriptions` (3 columns): Entity, Financial Year, Compliance Item (all raw UUIDs), Event Date, Filing Due Date, Form, Reference Type, Reference. `notes` is not shown |
| Checklist Progress card | antd `Progress` with percent = completed items ÷ all items (required and optional alike), and a table: Checklist (`title`), Category, Required, Completed, Status tag (green when completed, otherwise gold) |
| Activity History card | Table with `pageSize: 8`: Event, From, To, Event At, Notes. "Event At" is empty for rows the server writes automatically because those rows have no `event_at` and `created_at` is not in the API response |
| Actions | None (no status change, checklist tick, edit or review) |
| Forms | None |

What the batch asks the workspace to show — event type, entity, FY, event date, filing due date, form, readiness, checklist, activity history — is present, with entity and FY shown as identifiers rather than names.

---

## 4. API Client

`frontend/src/api/eventFilings.ts` over the shared axios instance `apiClient` (`frontend/src/api/client.ts`), which adds `Authorization` and `X-Tenant-ID` and retries once after a token refresh on 401.

| Function | Request | Used by |
| --- | --- | --- |
| `listEventFilings(params?)` | `GET /api/v1/event-filings` with optional `entity_id`, `event_category`, `status` | Directors appointment workflow (not by the PR-020 pages) |
| `listEventFilingTracking()` | `GET /api/v1/event-filings/tracking` | Dashboard; MCA / ROC dashboard |
| `createEventFiling(payload)` | `POST /api/v1/event-filings` (`entity_id`, `event_type`, `event_category`, `event_date`, optional `filing_due_date`, `form_code`, `notes`) | Dashboard create modal; PAS-3 workspace |
| `getEventFiling(workspaceId)` | `GET /api/v1/event-filings/{id}` | Workspace; PAS-3 workspace |
| `updateEventFiling(workspaceId, payload)` | `PATCH /api/v1/event-filings/{id}` (`workspace_status`, `readiness_status`, `notes`) | No caller in `frontend/src` |
| `listEventFilingChecklist(workspaceId)` | `GET /api/v1/event-filings/{id}/checklist` | Workspace; directors and PAS-3 pages |
| `updateEventFilingChecklistItem(workspaceId, itemId, payload)` | `PATCH /api/v1/event-filings/{id}/checklist/{itemId}` (`completed`, `status`, `notes`) | Directors appointment workflow; PAS-3 workspace |
| `listEventFilingHistory(workspaceId)` | `GET /api/v1/event-filings/{id}/history` | Workspace; directors and PAS-3 pages |

Exported types: `EventFilingWorkspace`, `EventFilingTracking`, `EventFilingCreate`, `EventFilingChecklistItem`, `EventFilingHistoryItem`. They mirror the backend schemas.

Not present: client functions for `POST …/checklist` and `POST …/history`. `frontend/src/api/directorsKmp.ts` also posts to `/api/v1/event-filings` through its own `createAppointmentFiling()`.

---

## 5. State and Caching

- Dashboard: TanStack Query through `useTenantQuery`, so query keys are `['tenant', <tenantId>, 'event-filings', 'tracking']` and `['tenant', <tenantId>, 'entities']`; data reloads when the active organisation changes and is shared with the MCA / ROC dashboard, which uses the same key. After a create, all `['tenant']` queries are invalidated.
- Workspace: local `useState` only. No cache, no retry, and the effect depends on `workspaceId` only, so it does not reload when the active organisation changes while the page is mounted.
- No Zustand store is used directly by these pages.

---

## 6. Loading, Empty and Error States as Built

| State | Dashboard | Workspace |
| --- | --- | --- |
| Loading | Stat cards show `-`; the tracking table is replaced by the `QueryState` skeleton | antd `Skeleton` inside a bare `<main className="pr-page">` until the workspace request resolves |
| Empty | Table empty text "No event filings yet", or "No events match these filters" when filters hide all rows; the progress panel shows "No events yet" | antd default for the checklist and history tables |
| Error | `QueryState` shows "Could not load event filings." with a Retry button (tracking query only; a failed entities query just leaves names blank) | None; the promises have no `catch`, so a failed workspace request leaves the skeleton in place indefinitely |
| Not found (404) | — | Same as error |

`docs/audits/pr058-frontend-ux-accessibility.md` (as committed on 2026-10-03) records for these files: `LOW - RAW_IDENTIFIER` on the dashboard (evidence `{row.id}`, the navigation template) and `LOW - ERROR_STATE` on the workspace page.

---

## 7. Permission-Aware UI as Built

None. `frontend/src/app/permissions.ts` is a placeholder and the pages do not read the membership role. The "Create Event" button is shown to every member; a member whose role is not `owner`, `admin` or `superuser` receives 403 from the API and sees the generic failure message. The server remains the authority.

---

## 8. Mock Screen Mapping

Mock: [`6.3 event-based-filing.png`](../mockscreens/06-mca-roc/6.3%20event-based-filing.png); prompt: [`event-based-filing.md`](../mockscreens/prompts/06-mca-roc/event-based-filing.md).

| Prompt element | As built | Status |
| --- | --- | --- |
| Columns: event type, company, event date, triggered form, statutory due date, status, filing readiness | Present; "filing readiness" is checklist completion | Built |
| Columns: responsible user, reviewer, signatory, risk | No data and no columns | Planned |
| Column: document checklist | Checklist count per row; item detail only on the workspace page | Partial |
| Filters: Entity, Event Type, Form, Due Date, Status, Assigned User | Entity, Event Type, Form, Status and search, client-side only; no Due Date or Assigned User filter | Partial |
| Statuses: Draft, Documents Pending, Under Preparation, Review, Ready to File, Filed, Overdue | Not defined; stored status is free text (default `NOT_STARTED`); `OVERDUE` is derived in the browser | Planned |
| Actions: Create Event, Prepare Form, Upload Documents, Validate, Send for Review, Mark Filed | Create Event (modal), Prepare Form and Upload Documents (navigation only); no Validate, Send for Review or Mark Filed | Partial |
| Summary cards: Open Events, Due Soon, Overdue, Ready to File | Present, plus Next Due Event; computed in the browser | Built |
| Common events listed (Director Appointment, Director Resignation, Registered Office Change, Share Allotment, Auditor Appointment, Capital Increase, Charge Creation, MGT-14) | No event catalogue; event type is free text and the category list is hard-coded in the modal | Planned |
| Sidebar "MCA / ROC → Event-Based Filings" active | Yes (label "Event Based Filing") | Built |

The workspace page has no mock of its own.

---

## 9. Design-System Usage

Root [DESIGN.md](../../DESIGN.md) is the source of truth for look and feel.

- Dashboard: built on the shared primitives — `Page`, `StatGrid`, `StatCard`, `FilterBar`, `FilterField`, `SectionCard`, `QueryState`, `StatusTag` / `statusTone`, `LinkButton` — plus `pr-*` classes (`pr-cols-2`, `pr-legend`, `pr-progress`, `pr-table-wrap`), `chartColors` from `frontend/src/app/theme.ts`, `frontend/src/utils/format.ts` for dates and `navigate()` from `frontend/src/app/hashRouter.ts`.
- Workspace: uses `Page` for the frame but antd `Card`, `Descriptions`, raw `Tag` colours and `Table` instead of `SectionCard`, `KeyValueGrid`, `StatusTag` and `ActivityList`; it does not use `QueryState`; dates are printed as returned by the API (ISO strings).

Target: rebuild the workspace page on the shared primitives listed above so it matches `DESIGN.md`.

---

## 10. Accessibility and Responsive Notes

- Row navigation uses `LinkButton`, a native `<button type="button">`, which is keyboard reachable.
- Readiness and status are conveyed by tag text as well as colour; the progress bars carry a percentage text next to them.
- No `aria-live` region announces loading or errors.
- The dashboard table sits in `pr-table-wrap`; the workspace page's three-column `Descriptions` has no small-screen handling.
- No accessibility testing was performed in this review.

---

## 11. Gaps Against Target

1. Proposed form code and due date from versioned rules in the create flow — Planned.
2. Edit workspace, change status, mark filed on the workspace page (`updateEventFiling()` exists but has no caller) — Planned.
3. Checklist interaction on the workspace page (tick items, add items, link documents) — Planned.
4. Send for Review / approve / reject — Planned.
5. Server-side filters and pagination; Due Date and Assigned User filters — Planned.
6. Entity, financial-year and user names instead of UUIDs on the workspace page — Planned.
7. Loading, error and not-found states via `QueryState` and data fetching via `useTenantQuery` on the workspace page — Planned.
8. Event-type catalogue and category list from configuration instead of free text and a hard-coded list — Planned.
9. Links from the workspace to form preparation (`#mca/forms`), validation runs, the filing register (`#filings`) and SRN details — Planned.
10. Permission-aware action visibility — Planned.
11. Component and end-to-end tests — Planned.

---

## 12. Addendum A: Work Order Screens

`Partial` (frontend v1 built 2026-10-05, against the backend contract in [API.md](API.md) section 8). Context in [SPEC.md](SPEC.md) section 14. Built screens are listed below with what is still missing.

### 12.1 Screens

| Screen | Route | Purpose | Status |
| --- | --- | --- | --- |
| New Work Order modal | opened from Client details, Company details, Event Based Filing and the Client Engagements row menu | Choose playbook, company, assignee, reviewer, due date and event date; engagement is optional ("No engagement" is allowed, reviewer defaults to the engagement partner); opens the work order after create | Built |
| Work Order workspace | `#event-filings/<id>` (the read-only workspace remains for events with no playbook) | Header with status, assignee, reviewer, due date, progress and engagement set or change; step rail and step panel by step type | Built |
| Step panel types | inside the workspace | Guidance, job inputs (date picker, 8-digit DIN), generate with unfilled placeholders marked, print preview, Word download, mark printed, upload linked to the draft it signs, meeting link, record SRN, challan and acknowledgement | Partial: PDF is produced through the browser print dialog; generate has no per-placeholder value entry (fill the job inputs and regenerate); the meeting step links to `#meetings` without auto-detecting the held meeting |
| Documents tab | tab on the work order | Three folders (Approvals, Drafts, Signed), version history with superseded styling, print, Word, mark printed | Built |
| Review tab | tab on the work order | Submit for review, approve, request changes, role-aware; 403 and 409 reasons from the API shown | Built |
| History tab | tab on the work order | Existing workspace history | Built |
| My Work rows | `#work/my-work` | `WORK_ORDER_STEP` tasks in a "Work Orders" tab with the company and its client; the title opens the work order | Partial: deep link needs the task to carry the workspace id (`event_filing_workspace_id`, `work_order_id` or a `related_reference` of type `EVENT_FILING_WORKSPACE`); otherwise it falls back to the company |
| Event Based Filing dashboard | `#event-filings` | Work orders show the assignee and step progress; "New Work Order" button | Built (progress and assignee need `playbook_code`, `assigned_user_name` and `progress_percent` on the tracking rows; the dashboard falls back to the checklist when absent) |

### 12.2 Behaviour

- The step rail shows state per step (blocked, ready, in progress, done, skipped) and the one next action.
- Guidance is shown in the step panel in plain language; statutory limits come from rules.
- Generate shows the merged text with unfilled placeholders highlighted; Print uses a print stylesheet with the letterhead and page breaks per document.
- Upload accepts PDF and image scans, shows the linked draft, and marks the document `SIGNED`.
- Permission-aware: assignee can work steps, reviewer approves, others read.
- Loading, empty, error and access states use the shared `QueryState` and Not Found card.

### 12.3 Mock screens produced

Files are in `specs/mockscreens/06-mca-roc/` unless noted; prompts are in `specs/mockscreens/prompts/06-mca-roc/`. They are captured from the running screens against mocked API data (Willfine Innovations change of name).

| Mock | File | Prompt |
| --- | --- | --- |
| 6.16 New Work Order modal, Change of name selected | `6.16 new-work-order-modal.png` | `work-order-new.md` |
| 6.17 Work Order workspace, step 3 of 14 active, inputs filled | `6.17 work-order-workspace.png` | `work-order-workspace.md` |
| 6.18 Documents tab, three folders and version history | `6.18 work-order-documents.png` | `work-order-documents.md` |
| 6.19 Board resolution in print layout | `6.19 work-order-print-preview.png` | `work-order-print-preview.md` |
| 6.20 Review tab, approve for filing | `6.20 work-order-review.png` | `work-order-review.md` |
| 6.21 Event Based Filing dashboard with work orders | `6.21 event-filing-with-work-orders.png` | (extends `event-based-filing.md`) |
| 13.9 My Work, Work Orders tab | `13-compliance/13.9 my-work-work-order-steps.png` | (extends `13-compliance/my-work.md`) |

The existing `6.3 event-based-filing.png` and `13.5 my-work.png` are kept as approved; 6.21 and 13.9 show the same screens with work orders.
