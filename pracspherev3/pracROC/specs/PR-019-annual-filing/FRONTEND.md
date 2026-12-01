# PR-019-annual-filing — FRONTEND.md

## 1. Purpose

This document describes the Annual Filing screens as they exist in `frontend/src/` and the target they
must reach. Both pages were opened and read on 2026-10-03 (the working tree was still changing that day;
re-check the files before relying on details). Neither is a `PendingScreen` placeholder: both call the API.
The dashboard can open (create) a workspace; the workspace page is read-only. Nothing was built or run for
this review.

Screens:

- Annual Filing Dashboard
- Annual Filing Workspace

---

## 2. Routes and Navigation

Routing is hash-based (`frontend/src/App.tsx`, `resolvePage`).

| Hash | Table | Page component | File |
| --- | --- | --- | --- |
| `#annual-filings` | `staticRoutes` | `AnnualFilingDashboardPage` | `frontend/src/pages/annual-filing/AnnualFilingDashboardPage.tsx` |
| `#annual-filings/<id>` | `patternRoutes`, pattern `^#annual-filings\/${ID}$` with `ID = '([0-9a-fA-F-]+)'` | `AnnualFilingWorkspacePage` with prop `workspaceId` | `frontend/src/pages/annual-filing/AnnualFilingWorkspacePage.tsx` |

Both render inside `ProtectedRoute` → `AuthBootstrap` → `AppLayout`.

Entry points:

| Where | Entry | Target |
| --- | --- | --- |
| Sidebar (`frontend/src/app/navigation.ts`, group key `mca`, label `MCA / ROC`) | child `Annual Filing` | `#annual-filings` |
| Main dashboard quick actions (`frontend/src/pages/dashboard/DashboardPage.tsx`, "New Filing" dropdown) | item `Annual Filing` | `#annual-filings` |
| MCA / ROC dashboard (`frontend/src/pages/mca/McaRocDashboardPage.tsx`) | "Annual Filing" button and "Annual Filings" module tile (workspace count from `listAnnualFilingTracking`) | `#annual-filings` |
| AGM register (`frontend/src/pages/meetings/components/MeetingRegister.tsx`, used by `AgmPage.tsx`) | "Open Annual Filing" button (AGM view only) | `#annual-filings` (the dashboard, not a specific workspace) |
| Notifications (`frontend/src/pages/shell/NotificationsPage.tsx`) | notification of type `annual_filing` | `#annual-filings/<id>` |
| Dashboard table row | entity name (`LinkButton`) | `#annual-filings/<row.id>` |
| Dashboard "Open FY Workspace" modal | on successful create | `#annual-filings/<created.id>` |

The `mca` navigation group's `prefixes` are `#validation-runs` and `#filing-references`; `#annual-filings`
is not listed there and does not need to be: `resolveActiveNav` matches a child when the hash equals the
child hash or starts with `<child hash>/`, so `#annual-filings/<id>` resolves to the `mca` group with the
"Annual Filing" child active (read from the code; no test asserts it).

The LLP counterpart `#llp-compliance/annual-filing` (`LlpAnnualFilingPage`) belongs to PR-029 and shares
no code with these pages.

---

## 3. API Client

`frontend/src/api/annualFilings.ts` over the shared `apiClient` (`frontend/src/api/client.ts`, which adds
`Authorization` and `X-Tenant-ID` and retries once after a token refresh on 401).

| Function | Request | Used by |
| --- | --- | --- |
| `listAnnualFilings(params?)` | `GET /api/v1/annual-filings` with optional `entity_id`, `financial_year_id`, `status` | no caller |
| `listAnnualFilingTracking()` | `GET /api/v1/annual-filings/tracking` | dashboard; `McaRocDashboardPage` |
| `getAnnualFiling(workspaceId)` | `GET /api/v1/annual-filings/{id}` | workspace |
| `updateAnnualFiling(workspaceId, payload)` | `PATCH /api/v1/annual-filings/{id}` | no caller |
| `listAnnualFilingChecklist(workspaceId)` | `GET /api/v1/annual-filings/{id}/checklist` | workspace |
| `updateAnnualFilingChecklistItem(workspaceId, itemId, payload)` | `PATCH /api/v1/annual-filings/{id}/checklist/{itemId}` with `completed`, `status`, `notes` | no caller |
| `listAnnualFilingHistory(workspaceId)` | `GET /api/v1/annual-filings/{id}/history` | workspace |
| `createAnnualFiling(payload)` | `POST /api/v1/annual-filings` with `entity_id`, `financial_year_id`, optional `xbrl_applicable`, `notes` | dashboard |

Types exported: `AnnualFilingWorkspace`, `AnnualFilingTracking` (workspace plus `financial_year_label`,
`checklist_total`, `checklist_completed`), `AnnualFilingWorkspaceUpdate` (the status fields and `notes`;
it omits `xbrl_applicable`), `AnnualFilingChecklistItem`, `AnnualFilingHistoryItem`. They mirror the read
schemas of the backend.

`POST …/checklist` and `POST …/history` have no client function. `updateAnnualFiling` and
`updateAnnualFilingChecklistItem` exist but no page calls them.

The dashboard also calls `listEntities` (`frontend/src/api/entities.ts`) and `listAllFinancialYears`
(`frontend/src/api/financialYears.ts`, `GET /api/v1/financial-years`) to resolve entity names, CINs, FY
labels and the FY's `annual_filing_due_date`.

---

## 4. Screens

### 4.1 Annual Filing Dashboard — wired

`AnnualFilingDashboardPage.tsx`

| Element | As built |
| --- | --- |
| Header | shared `Page`: title "Annual Filing Dashboard", subtitle, breadcrumbs MCA / ROC (`#mca`) › Annual Filings |
| Actions | "Open FY Workspace" (opens the create modal), "Prepare Forms" (`#mca/forms`), "Request Documents" (`#document-requests`) |
| Summary cards | `StatGrid` + `StatCard`: Entities in Scope (distinct `entity_id` in the filtered rows), AOC-4 Pending, Annual Return Pending, Overdue |
| Filters | `FilterBar`: Financial Year (distinct `financial_year_label`), Company, AOC-4 Status, MGT-7 / 7A Status (filters on `mgt7_status` only), free-text search on entity name or CIN. All filtering is client-side over the tracking response. |
| "Annual Filing Progress by Entity" | `SectionCard` listing the six workspaces with the highest checklist completion, as CSS progress bars |
| "Filing Status Distribution" | `SectionCard` with one bar per distinct `workspace_status`, coloured through `statusTone` |
| Table "Annual Filing Tracking" | antd `Table` inside `QueryState`, `rowKey="id"`, page size 10. Columns: Entity (name as `LinkButton` to the workspace, CIN below), FY (label), AGM, Financial Statements, Directors' Report, Auditor Report, AOC-4, MGT-7 / 7A (`mgt7a_status` when it is not `NOT_APPLICABLE`, else `mgt7_status`), XBRL (status only when `xbrl_applicable`), Filing Due, Progress (completed ÷ total checklist items), Status. Statuses render through `StatusTag`. |
| Export | "Export" writes the filtered rows to `annual-filings.csv` through `downloadCsv` (`frontend/src/utils/csv.ts`) |
| Create modal "Open FY Workspace" | antd `Form`: Company (required), Financial Year (required; options limited to the selected company's years), "XBRL filing applicable" checkbox, Notes. Calls `createAnnualFiling`; on success shows a message, invalidates every `['tenant', …]` query and navigates to the new workspace; a 409 shows "A workspace already exists for this company and financial year."; any other failure shows a generic message. |

Derived values computed in the page (not by the API):

- `DONE = {FILED, APPROVED, COMPLETED, NOT_APPLICABLE}`. AOC-4 Pending counts rows whose `aoc4_status` is
  not in `DONE`; Annual Return Pending counts rows where `mgt7_status` or `mgt7a_status` is not in `DONE`.
- Filing Due is the financial year's `annual_filing_due_date` (a manually entered PR-012 field), not a
  date computed from compliance rules.
- A row is overdue when that date is in the past and not both `aoc4_status` and `mgt7_status` are in
  `DONE`; `mgt7a_status` is not considered. Overdue rows show the Filing Due date in red and the status
  `OVERDUE` instead of `workspace_status`. `OVERDUE` is never stored.

### 4.2 Annual Filing Workspace — wired, read-only

`AnnualFilingWorkspacePage.tsx` (prop `workspaceId`)

| Element | As built |
| --- | --- |
| Header | shared `Page`: title "Annual Filing Workspace", breadcrumbs MCA / ROC › Annual Filings (`#annual-filings`) › Annual Filing Workspace; then antd `Tag` for `readiness_status` (green when `READY`, otherwise red) and `Tag` for `workspace_status` |
| Card "Workspace Summary" | antd `Descriptions` with three columns: Entity (`entity_id`), Financial Year (`financial_year_id`), AGM, Financial Statements, Auditor Report, Directors Report, AOC-4, MGT-7, MGT-7A, XBRL Applicable (Yes / No), XBRL Status |
| Card "Checklist Progress" | antd `Progress` with percent = completed items ÷ all items (required and optional alike), then a table: Checklist (`title`), Category, Required, Completed, Status (`Tag`, green when completed, otherwise gold) |
| Card "Activity History" | antd `Table`, page size 8: Event, From, To, Event At (`event_at`, raw ISO string), Notes |
| Actions | none |
| Forms | none |

Entity and financial year are shown as raw UUIDs. Workspace `notes`, checklist `notes` and
`related_reference_*`, and history `user_id` are not shown. "Event At" is empty for system-written history
rows because the backend sets no `event_at` for them.

---

## 5. State and Caching

- Dashboard: TanStack Query through `useTenantQuery` (`frontend/src/hooks/useTenantQuery.ts`) with keys
  `['annual-filings', 'tracking']`, `['entities']` and `['financial-years']`, each prefixed by
  `['tenant', <tenantId>]`; queries wait until an organisation is selected and are cached per tenant.
  Filter values are local `useState`.
- Workspace: local `useState`, loaded in a `useEffect` keyed on `workspaceId` with three independent
  requests. No query cache, and no reload when the active organisation changes while the page is mounted.

---

## 6. Loading, Empty and Error States as Built

| State | Dashboard | Workspace |
| --- | --- | --- |
| Loading | `QueryState` around the table; cards show `-` until data arrives | antd `Skeleton` until the workspace request resolves |
| Empty | "No annual filing workspaces yet. Open one for a company and financial year." or, with filters, "No workspaces match these filters" | antd default empty tables; progress 0% |
| Error | `QueryState` handles the tracking query; failures of the entities or financial-years queries are not reported (names and due dates stay blank) | none: promises have no `catch`, so a failed workspace request leaves the skeleton on screen indefinitely |
| Not found (404) | not applicable | same as error |

`docs/audits/pr058-frontend-ux-accessibility.md` (header as read on 2026-10-03: generated
2026-10-03T08:44:37Z, `PASS_WITH_REVIEW`, 208 low; the report is regenerated) lists `LOW - RAW_IDENTIFIER`
for the dashboard (evidence `{row.id}`, which is the navigation target, not displayed text) and
`LOW - ERROR_STATE` for the workspace page.

---

## 7. Permission-Aware UI as Built

None. `frontend/src/app/permissions.ts` is a placeholder and neither page reads the membership role. The
"Open FY Workspace" button is shown to every user; a member without the `owner` / `admin` / superuser role
gets 403 from the API, which the page reports as "Could not open the workspace. Check your permissions and
try again." Target: hide or disable write actions for users who would receive 403.

---

## 8. Mock Screens and Prompts

| Mock | Prompt | Relation |
| --- | --- | --- |
| `specs/mockscreens/06-mca-roc/6.2 annual-filing-dashboard.png` | [annual-filing-dashboard.md](../mockscreens/prompts/06-mca-roc/annual-filing-dashboard.md) | target for the dashboard |
| `specs/mockscreens/08-meetings/8.1 agm.png` | [agm.md](../mockscreens/prompts/08-meetings/agm.md) | AGM screen (PR-024) with an "Open Annual Filing" action |

Dashboard prompt versus build:

| Prompt element | Built |
| --- | --- |
| Financial year selector | yes, as the Financial Year filter |
| Entity | name and CIN |
| AGM status, financial statements status, directors report, auditor report | yes (table columns) |
| AOC-4 status, MGT-7 / MGT-7A status | yes |
| Filing due dates | one date per row, from the FY's manually entered `annual_filing_due_date` |
| Assigned preparer, reviewer, signatory | no (no data in the API) |
| Document readiness | no |
| Filing progress | yes, as checklist completion percentage |
| Filters: FY, Company, AOC-4 Status, MGT-7/MGT-7A Status, Owner | all except Owner |
| Statuses: Not Started, In Progress, Under Review, Ready to File, Filed, Overdue | free text from the API rendered by `StatusTag`; `OVERDUE` derived in the page; no fixed set |
| Actions: Open FY Workspace, Prepare AOC-4, Prepare MGT-7, Validate, Request Documents | Open FY Workspace and Request Documents; a generic "Prepare Forms" link to the form library; no Prepare AOC-4 / MGT-7 or Validate |
| Cards: Entities in Scope, AOC-4 Pending, Annual Return Pending, Overdue | yes |
| Chart: annual filing progress by entity | yes, as a top-six progress list (no chart library) |
| Sidebar: MCA / ROC → Annual Filings active | entry exists with label "Annual Filing" |

There is no mock screen for the workspace view.

---

## 9. Design-System Usage

[DESIGN.md](../../DESIGN.md) is the source of truth for look and feel.

- Dashboard: uses the shared primitives `Page`, `StatGrid`, `StatCard`, `FilterBar`, `FilterField`,
  `SectionCard`, `StatusTag`, `statusTone`, `LinkButton` and `QueryState` from `frontend/src/components/ui/`,
  `pr-*` classes (`pr-cols-2`, `pr-legend`, `pr-progress`, `pr-table-wrap`), `chartColors` from
  `frontend/src/app/theme.ts`, lucide-react icons, and `formatDate` / `humanize` from
  `frontend/src/utils/format.ts`. Some inline styles remain for bar widths and spacing.
- Workspace: uses `Page` for the header only; the body is antd `Card`, `Descriptions`, `Progress`, `Table`
  and `Tag` with raw upper-case status codes. Target: `KeyValueGrid` for the summary, `StatusTag` for every
  status, `ActivityList` for history, `QueryState` for loading, empty and error states.

---

## 10. Accessibility and Responsive Notes

- Dashboard: entity names are `LinkButton` elements carrying the entity name, so each row's link has a
  distinct accessible name. Statuses are conveyed by `StatusTag` text and colour. The overdue date is marked
  by colour only (the Status column also shows `OVERDUE`). The table sits in `pr-table-wrap`.
- Workspace: statuses are raw codes (`NOT_STARTED`); `Descriptions column={3}` does not adapt to narrow
  viewports; "Event At" is a raw ISO string (`formatDate` is not used).
- Neither page was checked in a browser or with assistive technology for this review.

---

## 11. Gaps Against Target

1. The workspace page is read-only: no status editing, checklist ticking or history note, although
   `updateAnnualFiling` and `updateAnnualFilingChecklistItem` exist in the client.
2. No client functions or UI for adding checklist items or history entries.
3. The workspace page shows raw UUIDs for entity and financial year and has no error state.
4. The workspace page does not use `useTenantQuery`, so it neither caches nor reacts to a tenant switch.
5. No assignee (preparer, reviewer, signatory), document-readiness or Owner filter; the API has no such data.
6. Overdue and due dates are computed in the browser from a manually entered FY date, not from versioned
   compliance rules (platform rule 2); MGT-7A is ignored in the overdue check.
7. No Prepare AOC-4, Prepare MGT-7 or Validate actions, and no links from the workspace to the FY
   workspace (`#financial-years/<id>`), form instances (`#mca/form-instances/<id>`), filing records
   (`#filings/<id>`), the AGM or the XBRL workspace.
8. No permission-aware rendering.
9. No frontend tests for either page.
