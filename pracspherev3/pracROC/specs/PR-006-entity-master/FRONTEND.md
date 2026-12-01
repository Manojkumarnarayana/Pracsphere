# PR-006-entity-master — FRONTEND.md

## 1. Purpose

This document describes the entity master screens as they exist in `frontend/src/pages/entities/`,
how they are routed and which API functions they call, and lists what the mock screens require that is
not built. The screens should follow the approved PracROC visual language and preserve the existing
application shell. Nothing was built or run in this review.

The pages were rebuilt after the generator script `scripts/P006.ps1` wrote them; the description below
follows the working tree on 2026-10-03, not the script.

---

## 2. Routes and Navigation

Routing is hash-based (`frontend/src/App.tsx`, `resolvePage`). Static routes are matched before patterns,
so `#entities/new` never falls through to the id pattern.

| Hash | Table | Page component | State |
| --- | --- | --- | --- |
| `#entities` | `staticRoutes` | `EntitiesPage` | Wired to the API |
| `#entities/new` | `staticRoutes` | `AddEntityPage` | Wired to the API |
| `#entities/<id>` | `patternRoutes` | `EntityDetailsPage` (`entityId`) | Wired to the API, read-only |
| `#entities/<id>/mca-comparison` | `patternRoutes` | `McaDataComparisonPage` (`entityId`) | Wired to the PR-007 company-master comparison API (not a `PendingScreen`) |

Entity-scoped routes owned by other batches: `#entities/<id>/company-master` (PR-007),
`#entities/<id>/llp-master` (PR-008), `#entities/<id>/financial-years` (PR-012).

Sidebar (`frontend/src/app/navigation.ts`): group `entities`, label "Entities", icon `Building2`,
landing hash `#entities`, extra prefix `#financial-years`, children "All Entities" (`#entities`) and
"Add Entity" (`#entities/new`). The command palette
(`frontend/src/components/command-palette/CommandPalette.tsx`) offers the quick action
"Add Company / LLP" pointing at `#entities/new`. `#entities/<id>/mca-comparison` is reached from the
"Compare with MCA" row action on the list and the "MCA Comparison" section link on the detail page
(both hidden for `LLP` entities); it has no sidebar entry.

---

## 3. Screens

### 3.1 Entity List — `EntitiesPage.tsx` (wired)

- Data (all through `useTenantQuery`): `listEntities()` with no parameters, `listClients()`,
  `listMembers()` (`api/access.ts`), `listComplianceItems()` and `listFilings()`. Search and every filter
  are applied in the browser to the full list; the server-side `q`, `entity_type`, `status` and
  `client_id` parameters are not used by this page.
- Header: `Page` title "Entities", primary button "Add Entity" (navigates to `#entities/new`).
- Filters (`FilterBar` / `FilterField`): search box over legal name, entity code, identifier, PAN and client
  name; Entity Type, Client, ROC, Status, Compliance Health and Assigned Manager selects. Type, ROC and
  status options are derived from the loaded rows, not from a fixed list.
- Summary cards (`StatCard`): Total Entities, Companies (`entity_type` not `LLP`), LLPs, Attention Required.
- Table (client-side pagination, page size 10): Company / LLP Name (legal name over entity code, opens
  `#entities/<id>`), CIN / LLPIN / FCRN, Entity Type, Client, ROC, Incorporation Date, Entity Status
  (`StatusTag`), Compliance Health and Next Filing (derived from compliance items), Assigned Manager
  (from tenant members), Actions ("Open"; menu with Company / LLP master, Compare with MCA, Financial years,
  Open client).
- Also: CSV export of the filtered rows (`utils/csv.ts`), and cards "Entity Type Mix" (`DonutChart`),
  "Compliance Health Distribution" and "Recent Entity Activity" (derived from filings with a
  `submitted_at`).
- Not present: Import MCA Master, Edit and Archive actions; a financial-year column.

### 3.2 Add Entity — `AddEntityPage.tsx` (wired)

- antd `Form` inside `Page` and three `SectionCard`s. Initial values `entity_type` = `COMPANY`,
  `status` = `ACTIVE`, `client_id` from the `client_id` hash parameter (`#entities/new?client_id=…`).
- Fields: Legal Name (required), Entity Type (`COMPANY`, `LLP`, `FOREIGN_COMPANY`, `SECTION_8`, `OTHER`),
  Client (`SearchSelect` from `listClients`; typed text matching one client is kept on blur), Status (`ACTIVE`, `DORMANT`, `INACTIVE`),
  Incorporation Date, ROC Jurisdiction; one of CIN / LLPIN / FCRN depending on the type; Registration
  Number, PAN, TAN, GSTIN; Authorised Capital (labelled "Total Contribution" for an LLP), Paid-up Capital,
  Business Activity. That is 14 visible inputs covering 16 of the 26 `EntityCreate` fields.
- Client-side checks only: CIN pattern `^[LU][0-9]{5}[A-Z]{2}[0-9]{4}[A-Z]{3}[0-9]{6}$` and PAN pattern
  `^[A-Z]{5}[0-9]{4}[A-Z]$`; identifiers are upper-cased as typed. The server does not apply these checks.
- Incorporation Date uses the shared `DateInput` (`components/ui/DateInput.tsx`): typed `DD/MM/YYYY`
  (also `D/M/YYYY`, `DD-MM-YYYY`, `DD.MM.YYYY`, `DD MMM YYYY`, `YYYY-MM-DD`) is committed on blur or
  Enter so the calendar and text stay in sync; unreadable text fails `validDateRule` with a field error.
  A complete valid date is also committed as it is typed (`typedDateToCommit`), so a save that never
  blurs the field (script click, assistive tools) keeps it; text set without focus is committed as it
  arrives. Future dates are disabled.
- Entity Details shows a tag per classification flag saved on the company profile (One Person Company,
  Small Company, Section 8, Foreign Company) next to the status tag (`companyFlagLabels`).
- Enter inside a date picker or select confirms that control only (`preventEnterSubmitFromWidgets` on
  the form); Enter in a plain text input still submits.
- Duplicate guard (`pages/entities/components/duplicates.tsx`, same rules as the API): while typing, the
  form compares the legal name, CIN/LLPIN/FCRN (whichever the entity type shows), PAN, GSTIN and
  registration number against the loaded entities. Every clashing field is marked in error with an
  inline message such as "An entity with this CIN already exists: WILLFINE INNOVATIONS PRIVATE LIMITED
  (ENT-00002)", where the name links to `#entities/<id>`; an error alert above the form lists each
  clash, and Save is disabled. If the API still returns the structured 409 (`DUPLICATE_ENTITY`), the same inline error is
  shown from the response until the form is edited again. Edit Company Master uses the same guard and
  ignores the entity being edited.
- Submit: trims strings (empty becomes `null`), sends the date as `YYYY-MM-DD`, calls
  `createEntity(payload)`, invalidates the `['tenant']` queries (so the Clients "Active Entities" count
  and the Entities "Client" column refresh), shows a success message and navigates to
  `#entities/<new id>`. On failure it shows the API's `detail` (e.g. the 409 duplicate message) or a
  generic message. Cancel returns to the client or to `#entities`.
- Company Master (`CompanyMasterPage.tsx`): the edit form also covers Client, Incorporation Date
  (`DateInput`) and authorised/paid-up capital. When no MCA snapshot exists the comparison API reports
  every field as `NOT_SYNCED`; the page shows "Not synced yet" instead of open differences, and open
  `DATA_CONFIRMATION` work tasks for the entity appear in a "Pending Confirmation" card.
- Not present: assigned manager, category, class, sub-category, listing status, e-mail, phone, website,
  Udyam number, NIC code; address, registration and financial-year inputs.

### 3.3 Entity Overview — `EntityDetailsPage.tsx` (wired, read-only)

- Data (through `useTenantQuery`): `getEntity`, `getEntityOverview`, `listComplianceItems`,
  `listFilings`, `listDocuments` and `listMeetings` (each filtered by `entity_id`), and `listClients`.
- Header: legal name, subtitle with CIN / LLPIN, type, incorporation date and ROC; `StatusTag`; buttons
  Prepare Filing (`#mca/forms`), Meetings, Documents, Add Director (`#directors/appointments`) and a
  section menu. A section strip links to Master Data (company or LLP master), MCA Comparison (not for
  LLPs), Financial Years and the tenant-wide Directors, Shareholders, Capital, Meetings, Registers,
  Compliance, Documents and DSC pages; the Filings link opens the Filed Forms Register filtered to this
  company (`#filings?entity=<id>`, 2026-10-03).
- Stat cards: Compliance Score, Directors and Shareholders (from the overview endpoint), Upcoming Filings,
  Open Issues.
- "Company Information" / "LLP Information" (`KeyValueGrid`): 19 master fields including client name,
  TAN, e-mail, phone, website, NIC code and Udyam number; its "Edit" link opens the PR-007 / PR-008 master
  page. This page itself has no edit form.
- Cards: Compliance Trend (recharts bar chart), Compliance Status (`DonutChart`), Upcoming Filings,
  Recent MCA Filings (filing date "To confirm" when empty, status label from `utils/filingStatus.ts`,
  "View All" → `#filings?entity=<id>`), Key People and DSC (from `getEntityOverview`), Meetings, Documents,
  Activity Timeline (filings appear on their filing date, or on their event date when the filing date is
  still to confirm, titled with form, event, SRN and status).
- Registration card shows the current registered office (`listEntityAddresses`, first `REGISTERED` row, formatted by
  `components/officeAddress.formatAddress` with the district; PR-066).
- Not present: registrations (`listEntityRegistrations` is exported but no page calls it), financial-year
  settings, assigned manager.

### 3.4 MCA Data Comparison — `McaDataComparisonPage.tsx` (wired, PR-007 API)

- Not written by any generator script. Data: `getEntity` (`api/entities.ts`) plus
  `getCompanyMasterComparison`, `listCompanyMasterHistory` and `reviewCompanyMaster`
  (`frontend/src/api/companyMaster.ts`), which call `GET /api/v1/entities/{id}/company-master-comparison`,
  `GET …/company-master-history` and `POST …/company-master-review` in
  `backend/app/api/v1/company_master.py` (PR-007, company types only; an LLP gets 400).
- Renders stat cards (Matched, Changed, Review Required), filters (search, Difference Type, Data Group,
  Review Status), a selectable field table with per-row decisions `ACCEPT_MCA`, `KEEP_INTERNAL`,
  `FLAG_FOR_REVIEW`, bulk "Accept Selected Changes" (with confirmation) and "Flag for Review", CSV export,
  and cards for sync / source information, review summary and recent review actions.
- The comparison reads the MCA snapshot stored on the PR-007 sync state; no live MCA call exists (PR-033).
  This screen belongs functionally to PR-007 / PR-033 and is listed here only because it is routed under
  the entity.

---

## 4. API Client — `frontend/src/api/entities.ts`

| Function | Request | Used by (pages) |
| --- | --- | --- |
| `listEntities(params?)` | `GET /api/v1/entities` (`q`, `entity_type`, `status`, `client_id`) | `EntitiesPage`, `DashboardPage` and 26 other pages (entity pickers and name lookups) |
| `getEntity(entityId)` | `GET /api/v1/entities/{id}` | `EntityDetailsPage`, `McaDataComparisonPage`, `CompanyMasterPage`, `LlpMasterPage`, `FinancialYearsPage` and others |
| `createEntity(payload)` | `POST /api/v1/entities` (payload typed `Record<string, unknown>`) | `AddEntityPage` |
| `listEntityAddresses(entityId)` | `GET /api/v1/entities/{id}/addresses` | `EntityDetailsPage`, `CompanyMasterPage` edit form, AI drafting review, meeting create (PR-066) |
| `listEntityRegistrations(entityId)` | `GET /api/v1/entities/{id}/registrations` | no page |
| `updateEntity(entityId, payload)` | `PATCH /api/v1/entities/{id}` | `CompanyMasterPage` (PR-007) |
| `createEntityAddress(entityId, payload)` | `POST /api/v1/entities/{id}/addresses` | no page |
| `setEntityOffice(entityId, type, payload)` | `PUT /api/v1/entities/{id}/offices/{type}` | `CompanyMasterPage` edit form (PR-066) |
| `updateEntityAddress(entityId, addressId, payload)` | `PATCH /api/v1/entities/{id}/addresses/{addressId}` | no page yet (PR-066) |
| `getEntityOverview(entityId)` | `GET /api/v1/entities/{id}/overview` | `EntityDetailsPage` |

Types exported: `EntityRow`, `EntityDetail`, `EntityAddress`, `EntityRegistration`, `EntityKeyPerson`,
`EntityDsc`, `EntityOverview` (they mirror the backend read models). Missing client functions: create
registration, get / put financial-year settings. The shared `apiClient` (`frontend/src/api/client.ts`)
adds `Authorization` and `X-Tenant-ID` and retries once after a 401 refresh.

---

## 5. State and Caching

All four pages read through `useTenantQuery` (`frontend/src/hooks/useTenantQuery.ts`), whose query key
starts with `['tenant', <active tenant id>, …]`, so data is cached per organisation and refetched when the
active organisation changes. Keys used: `['entities']`, `['entities', id]`, `['entities', id, 'overview']`,
`['entities', id, 'mca-comparison']`, `['entities', id, 'master-history']`. After a create or a review
decision the pages invalidate every `['tenant']` query. Navigation uses `navigate` from
`frontend/src/app/hashRouter.ts`.

---

## 6. Loading, Empty and Error States As Built

| Screen | Loading | Empty | Error |
| --- | --- | --- | --- |
| Entity List | `QueryState` skeleton | table text "No entities yet" / "No entities match these filters" | `QueryState` alert with Retry |
| Add Entity | save button `loading` | not applicable | `message.error` on a failed save |
| Entity Overview | `QueryState` skeleton per card | antd `Empty` per card ("No people recorded", "No DSC linked", …) | `QueryState` alert with Retry |
| MCA Data Comparison | `QueryState` skeleton | table empty text | `QueryState` alert; `message.error` on a failed review |

`docs/audits/pr058-frontend-ux-accessibility.md` (generated 2026-10-03, 221 Low findings overall) lists a
Low `RAW_IDENTIFIER` finding for `EntitiesPage`, `EntityDetailsPage` and `McaDataComparisonPage` (evidence
`{row.id}`, used as a React key). Re-read the report before quoting; it is regenerated.

---

## 7. Permission-Aware UI

None. `frontend/src/app/permissions.ts` is a placeholder. "Add Entity", the add form and the comparison
decision buttons are shown to every signed-in user; a plain member receives 403 from the API and the page
shows an error message.

---

## 8. Mock Screens

| Mock | Prompt | Screen | Coverage |
| --- | --- | --- | --- |
| `specs/mockscreens/03-entities/3.2 entity-list.png` | `specs/mockscreens/prompts/03-entities/entity-list.md` | `EntitiesPage` | summary cards, six filters, table columns including health, next filing and manager, charts, activity |
| `specs/mockscreens/03-entities/3.3 entity-overview.png` | `specs/mockscreens/prompts/03-entities/entity-overview.md` | `EntityDetailsPage` | master data, stat cards, compliance charts, filings, people, DSC, meetings, documents, activity |
| `specs/mockscreens/03-entities/3.4 mca-data-comparison.png` | `specs/mockscreens/prompts/03-entities/mca-data-comparison.md` | `McaDataComparisonPage` | comparison table, filters, decisions, sync information |
| `specs/mockscreens/03-entities/3.1 company-master.png` | `specs/mockscreens/prompts/03-entities/company-master.md` | PR-007 `CompanyMasterPage` | see PR-007 |

Coverage is a static reading of the page source against the prompt; no screenshot comparison was made.
The comparison prompt asks for "MCA Intelligence → MCA Data Comparison" to be the active navigation item,
while the route as built sits under the entity (`#entities/<id>/mca-comparison`).

---

## 9. Design System

Root `DESIGN.md` is the source of truth. The four pages use the shared `frontend/src/components/ui`
primitives: `Page` (title, breadcrumbs, actions), `StatCard` / `StatGrid`, `SectionCard`, `FilterBar` /
`FilterField`, `StatusTag`, `KeyValueGrid`, `QueryState`, `DonutChart`, `ActivityList`, `Avatar` /
`NameCell` / `LinkButton`, and the `pr-*` layout classes from `frontend/src/styles/global.css`. Some
inline styles remain (section strip, card titles, chart colours in `EntityDetailsPage`).

---

## 10. Accessibility and Responsive Notes

- Row actions are buttons; the "more actions" buttons carry `aria-label`s, and the detail section strip is
  a `<nav aria-label="Entity sections">` with `aria-current` on Overview.
- Form items carry labels through antd `Form.Item`; icons in card titles are `aria-hidden`.
- Status is conveyed by tag colour plus text.
- Tables sit in `pr-table-wrap` containers and layouts use `pr-cols-*` grid classes; small-screen
  behaviour was not checked in a browser.
- Dates and amounts go through `frontend/src/utils/format.ts` (`formatDate`, `formatINR`, `humanize`).

---

## 11. Gaps Against Target

1. Edit of PR-006 fields not covered by the company / LLP master pages, add / edit address, add / edit
   registration, financial-year settings — Planned.
2. Assigned-manager selector and the remaining ten `EntityCreate` fields on the add form — Planned.
3. Server-side search, filters and pagination for the list (the page loads every entity) — Planned.
4. Addresses and registrations on the detail page — Planned.
5. Entity-level layout (`frontend/src/layouts/EntityLayout.tsx` is a placeholder; the section strip is
   inline in `EntityDetailsPage`) — Planned.
6. Live MCA data behind the comparison screen — Planned (PR-033).
7. Permission-aware hiding of mutating actions — Planned (PR-047).
8. Component and end-to-end tests for these screens — Planned.
