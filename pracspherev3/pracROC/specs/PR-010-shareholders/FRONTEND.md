# PR-010-shareholders — FRONTEND.md

## 1. Purpose

This document describes the shareholder / member screens: their routes, what each screen renders and calls
as built, how they map to the approved mock screen, and what remains to reach the target design.
Look and feel is governed by root [DESIGN.md](../../DESIGN.md); tokens are not restated here.

---

## 2. Routes and navigation

Routing is hash-based (`frontend/src/App.tsx`, resolved by `resolvePage(hash)`).

| Hash | Table in `App.tsx` | Component | State |
|---|---|---|---|
| `#shareholders` | `staticRoutes` | `ShareholdersPage` | Wired to the API |
| `#shareholders/<id>` | `patternRoutes`, pattern `` new RegExp(`^#shareholders\/${ID}$`) `` with `ID = '([0-9a-fA-F-]+)'` | `ShareholderDetailsPage` (`shareholderId` prop) | Wired to the API (read-only) |

Sidebar (`frontend/src/app/navigation.ts`): group key `share-capital`, label "Share Capital", child
`{ label: 'Shareholders / Members', hash: '#shareholders' }`. The group's other children are
"Capital Overview" (`#share-capital`), "Share Certificates" (`#share-certificates`), "Share Transfers"
(`#share-transfers`) and "PAS-3 Workspace" (`#share-capital/pas-3`); they belong to PR-027 / PR-028.

Other pages outside this batch read this module's register endpoint through `listShareholderRegister`:
`ShareCapitalDashboardPage` (`#share-capital`), `ShareTransfersPage` (`#share-transfers`) and
`ShareCertificatesDashboardPage` (`#share-certificates`). `#registers/mgt-1` → `Mgt1RegisterPage` (PR-026) is
built, but on the statutory-register entries API (`listRegisterEntries({ register_code: 'MGT-1' })` through
`registers/components/RegisterView.tsx`), with its own manually entered member rows; it does not read this
module's tables or the `/shareholders/register` endpoint.

Both pages render inside `ProtectedRoute` and `AppLayout`, like every other routed page.

---

## 3. Screen: Shareholders / Members (`ShareholdersPage.tsx`)

File: `frontend/src/pages/shareholders/ShareholdersPage.tsx`. Wired, not a placeholder. It is built on the
register endpoint (`GET /api/v1/shareholders/register`), so it is entity-centric: one table row per holding,
or per membership that has no holding.

### 3.1 Data loaded

| Query (`useTenantQuery` key) | API function | Purpose |
|---|---|---|
| `['shareholders', 'register', entityId]` | `listShareholderRegister({ entity_id })` | register rows, refetched when the Company filter changes |
| `['share-capital', 'transactions', 'TRANSFER']` | `listAllShareCapitalTransactions({ transaction_type: 'TRANSFER' })` (`frontend/src/api/shareCapital.ts`, PR-027) | "Pending Transfers" count |
| `['entities']` | `listEntities()` (`frontend/src/api/entities.ts`, PR-006) | company names for the filter, the Company column and the CSV |

### 3.2 What it renders

- `Page` header: title "Shareholders / Members", subtitle, breadcrumbs "Share Capital" (`#share-capital`) →
  "Shareholders / Members".
- `StatGrid` of five `StatCard`s computed client-side from rows whose `membership_status` is `ACTIVE`:
  "Total Members" (distinct `shareholder_id`), "Total Shares" (sum of `Number(shares_held)`), "Promoter
  Holding" and "Non-Promoter Holding" (share of the total; a row is a promoter when `promoter_status`
  upper-cased starts with `PROMOTER`), "Pending Transfers" (transfer transactions whose status is not
  `COMPLETED`, `REGISTERED`, `CANCELLED` or `REJECTED`; clicking navigates to `#share-transfers`).
- "Ownership Distribution" `SectionCard` with a `DonutChart` (Promoters vs Non-Promoters) and a "Holding
  Type" card listing share totals and percentages by `holder_type`.
- `FilterBar`: Company (entity select, server-side via `entity_id`), Share Class, Holding Type
  (`holder_type`), Promoter Status (Promoter / Non-Promoter), Status (`membership_status`), and a search box
  matching name, folio or PAN. All filters except Company are applied client-side to the loaded rows; the
  Share Class, Holding Type and Status options are the distinct values present in the data.
- antd `Table` (`rowKey="membership_id"`, page size 10) with columns Shareholder Name (`NameCell` that
  navigates to `#shareholders/<shareholder_id>`, plus a green "Promoter" `StatusTag`), Company (hidden when a
  company is selected), Folio, PAN, Share Class, No. of Shares, % Holding, Certificates, Distinctive Numbers,
  Member Since, Beneficial Owner, Nominee, Joint Holder, Holding Status (`StatusTag` of `holding_status`, or
  `membership_status` when there is no holding), Contact (phone and email).

### 3.3 Actions and forms

| Action | Behaviour | API function |
|---|---|---|
| Add Shareholder | modal form: Holder Type (required; `INDIVIDUAL`, `BODY_CORPORATE`, `HUF`, `TRUST`, `LLP`, `FOREIGN_NATIONAL`), Name (required, not blank), PAN (max 10 characters, upper-cased as typed), Email (antd `email` rule), Phone, City, Address (`address_line1`); `initialValues` sets `country: 'India'` | `createShareholder` |
| Allot Shares | navigates to `#share-capital` | — |
| Transfer Shares | navigates to `#share-transfers` | — |
| Certificates | navigates to `#share-certificates` | — |
| Export Register of Members | client-side CSV `register-of-members.csv` of the filtered rows (`downloadCsv` in `frontend/src/utils/csv.ts`); disabled when no rows | — |
| Open a holder | name cell navigates to `#shareholders/<shareholder_id>` | — |

On a successful create the modal closes, `message.success('<name> added')` is shown, every `['tenant', …]`
query is invalidated and the page navigates to the new holder's details page. On any failure it shows the
fixed message "Could not add the shareholder. Check your permissions and try again."; the API `detail` is not
shown. The form has no `address_line2`, `state`, `postal_code`, `country` or `status` field. Memberships and
holdings cannot be added from the UI (the modal's hint text points to the shareholder's page, which is
read-only).

---

## 4. Screen: Shareholder details (`ShareholderDetailsPage.tsx`)

File: `frontend/src/pages/shareholders/ShareholderDetailsPage.tsx`. Wired, read-only.

On mount (and when `shareholderId` changes) it fires six independent requests in `useEffect`:
`getShareholder`, `listMemberships`, `listHoldings`, `listNominees`, `listBeneficialOwners`,
`listHoldingHistory`.

Sections rendered inside the `Page` primitive (title = holder name; breadcrumbs "Share Capital" →
"Shareholders" (`#shareholders`) → holder name):

| Card | Columns / fields | Empty text |
|---|---|---|
| Header tags | `holder_type`, `status` (green when `ACTIVE`) | — |
| Shareholder Master | PAN, Email, Phone (`Descriptions`, 3 columns) | `-` per missing value |
| Memberships / Folios | Entity (`entity_id`, raw UUID), Folio, Member Since, Promoter Status, Status | "No memberships recorded" |
| Current Holdings | Class, Shares, Holding %, Face Value, Certificates, Distinctive Nos., Status | "No holdings recorded" |
| Beneficial Ownership | Beneficial Owner, PAN, Ownership %, Declaration, SBO Status | "No beneficial-owner records" |
| Nominees | Nominee, Relationship, Effective Date, Status, Document | "No nominees recorded" |
| Holding History | Date, Event, Class, Before, Change, After, Holding %, Reference | "No holding history recorded" |

Not rendered: joint holders (`listJointHolders` exists in the client but this page does not call it),
address, cessation date, any add / edit action, any link to the entity.

---

## 5. API client (`frontend/src/api/shareholders.ts`)

| Function | Call | Used by |
|---|---|---|
| `listShareholders(params?)` | `GET /api/v1/shareholders` with `q`, `holder_type`, `status` | no page |
| `getShareholder(id)` | `GET /api/v1/shareholders/{id}` | details page |
| `listMemberships(id)` | `GET .../memberships` | details page |
| `listHoldings(id)` | `GET .../holdings` | details page |
| `listNominees(id)` | `GET .../nominees` | details page |
| `listBeneficialOwners(id)` | `GET .../beneficial-owners` | details page |
| `listHoldingHistory(id)` | `GET .../holding-history` | details page |
| `createShareholder(payload)` | `POST /api/v1/shareholders` | list page modal |
| `listShareholderRegister(params?)` | `GET /api/v1/shareholders/register` with `entity_id` | list page; share-capital, share-transfers and share-certificates dashboards |
| `listJointHolders(id)` | `GET .../joint-holders` | no page |
| `updateShareholder(id, payload)` | `PATCH /api/v1/shareholders/{id}` (`holder_type`, `name`, `pan`, `email`, `phone`, `status`) | no page |

Exported types: `ShareholderRow`, `Membership`, `Holding`, `Nominee`, `BeneficialOwner`, `HoldingHistory`,
`ShareholderCreatePayload`, `ShareholderRegisterRow`, `JointHolder`. Decimal fields are typed `string | null`.

Backend routes with no client function: `POST` for memberships, holdings, joint holders, nominees,
beneficial owners and holding history.

All calls go through `apiClient` (`frontend/src/api/client.ts`), which adds `Authorization` and
`X-Tenant-ID` from the auth and tenant stores and retries once after a token refresh on `401`.

---

## 6. State and caching

- List page: TanStack Query through `frontend/src/hooks/useTenantQuery.ts`, so keys are prefixed with
  `['tenant', <active tenant id>]`, results are cached per organisation and nothing is fetched until an
  organisation is selected. Filter state is local `useState`.
- Details page: plain `useState` + `useEffect`; results are not cached, not keyed by tenant and not
  refetched when the organisation is switched while the page is open.

---

## 7. Loading, empty and error states as built

| State | List page | Details page |
|---|---|---|
| Loading | `QueryState` skeleton for the chart and the table; stat cards show `-` until data arrives | antd `Skeleton` until the holder arrives; no indicator for the five sub-lists |
| Empty | table text "No members recorded yet", or "No members match these filters" when filters exclude every row; "No holdings recorded" in the Holding Type card | antd `Empty` per card with the texts in section 4 |
| Error | `QueryState` shows "Could not load register of members." with a Retry button; create errors use `message.error` | no `.catch` on any of the six promises: a failed holder request leaves the skeleton on screen indefinitely |

`docs/audits/pr058-frontend-ux-accessibility.md` records, for these files: `LOW - ERROR_STATE` (details page)
and `LOW - RAW_IDENTIFIER` (`{row.shareholder_id}` in the list page, which is used in the navigation hash
rather than shown as text).

---

## 8. Permission-aware UI as built

None. `frontend/src/app/permissions.ts` is a placeholder. "Add Shareholder" is shown to every signed-in
user; a user without the `owner` / `admin` role sees only the generic failure message after submitting.

---

## 9. Mapping to mock screens

Mock: `specs/mockscreens/05-share-capital/5.5 shareholders-members.png`
Prompt: `specs/mockscreens/prompts/05-share-capital/shareholders-members.md`

| Prompt requirement | As built | Status |
|---|---|---|
| Columns: name, folio, PAN, share class, number of shares, percentage, certificate numbers, distinctive numbers, beneficial owner, nominee, joint holder, holding status, contact | all present | Built |
| Column: acquisition date | "Member Since" (`member_since`) stands in; no per-holding acquisition date exists | Partial |
| Filters: Share Class, Holding Type, Promoter Status, Status | present (client-side) | Built |
| Filter: Beneficial Ownership | absent | Planned |
| Statuses: Active, Transferred, Transmitted, Pending Update | free-text status rendered by `StatusTag`; no controlled vocabulary | Partial |
| Actions: Add Shareholder, Export Register of Members | modal form; client-side CSV | Built |
| Actions: Allot Shares, Transfer Shares, Generate Certificate | buttons navigate to the PR-027 / PR-028 screens | Partial |
| Action: Transmission | absent | Planned |
| Summary cards: Total Members, Total Shares, Promoter Holding, Non-Promoter Holding, Pending Transfers | all five | Built |
| Chart: ownership distribution | promoter / non-promoter donut and holding-type breakdown | Built |
| "Share Capital → Shareholders / Members" active in the sidebar | sidebar entry exists | Built |

The Register of Members mock (`specs/mockscreens/09-registers/9.3 register-of-members-mgt-1.png`, prompt
`specs/mockscreens/prompts/09-registers/register-of-members-mgt-1.md`) is owned by PR-026 and listed here
only because it covers the same members; as built, `Mgt1RegisterPage` keeps its own register entries and does
not read this module's data. There is no mock for the details page.

---

## 10. Design-system usage

- List page: built on the shared primitives in `frontend/src/components/ui/` (`Page`, `StatGrid`,
  `StatCard`, `SectionCard`, `DonutChart`, `FilterBar`, `FilterField`, `NameCell`, `StatusTag`, `QueryState`)
  and `pr-*` classes from `frontend/src/styles/global.css`, with `chartColors` from `frontend/src/app/theme.ts`.
  The Holding Type card still uses some inline styles.
- Details page: uses `Page` for the header, but the body is raw antd `Card`, `Descriptions`, `Table` and
  `Tag`, not `SectionCard`, `KeyValueGrid`, `StatusTag` or `QueryState`. Target: move it onto the primitives so
  it follows `DESIGN.md`.

---

## 11. Accessibility and responsive notes

- The list page wraps the table in `pr-table-wrap`; the details page tables have no horizontal-scroll handling.
- Status is conveyed by tag text as well as colour.
- The list page formats dates and quantities with `formatDate` / `formatNumber` (`frontend/src/utils/format.ts`);
  the details page shows raw ISO dates and raw decimal strings.
- The details page has no error region and no `aria-live` announcement.
- Static reading: the list table uses `rowKey="membership_id"`, but the register returns one row per holding,
  so a membership with several holdings produces duplicate row keys.

---

## 12. Gaps against target

1. Show joint holders on the details page (`listJointHolders` is available).
2. Add create / edit flows for memberships, holdings, joint holders, nominees, beneficial owners and history,
   and holder edit (wire `updateShareholder`).
3. Show the entity name (link to `#entities/<id>`) instead of the UUID in memberships on the details page.
4. Add error states and retry on the details page; move its loading to `useTenantQuery`.
5. Use a unique table row key on the list page (for example `holding_id ?? membership_id`).
6. Add the Beneficial Ownership filter and a Transmission action; move filtering and paging server-side once
   the register endpoint supports it.
7. Hide or disable mutating actions for users who lack the permission, once a permission helper exists.
8. Mask PAN where the role requires it.
9. Add component tests (none exist for this module; the Vitest route-table test
   `frontend/src/app/routes.test.tsx` only asserts that the sidebar hash `#shareholders` resolves to its page).
10. Rebuild the details page on `useTenantQuery` / `QueryState` and the shared primitives; today it is a legacy
    page moved onto the `Page` frame only (breadcrumbs and title), with `useEffect` fetching, raw antd cards and
    raw API strings.
