# PR-028-share-certificates — FRONTEND.md

## 1. Purpose

This document describes the frontend of PR-028 Share Certificates as it exists in the working tree — routes,
screens, API calls and states — and the gaps against the mock screen and the target specification.
Static review of 2026-10-03; the application was not built or run.

---

## 2. Routes and navigation

Routing is hash-based (`frontend/src/App.tsx`, `resolvePage(hash)`); there is no React Router table.

| Hash | Resolved by | Page component |
|---|---|---|
| `#share-certificates` | `staticRoutes` | `ShareCertificatesDashboardPage` |
| `#share-certificates/<id>` | `patternRoutes`, pattern `^#share-certificates\/${ID}$` with `ID = '([0-9a-fA-F-]+)'` | `ShareCertificateDetailsPage` with prop `certificateId` |

Sidebar entry (`frontend/src/app/navigation.ts`): group "Share Capital" (`key: 'share-capital'`) →
child `{ label: 'Share Certificates', hash: '#share-certificates' }`, alongside Capital Overview,
Shareholders / Members, Share Transfers and PAS-3 Workspace.

Both pages are rendered inside the authenticated shell (`frontend/src/layouts/AppLayout.tsx`).

---

## 3. Screen: Share Certificates dashboard

File: `frontend/src/pages/share-certificates/ShareCertificatesDashboardPage.tsx`.
Status: **wired to the API, with create and status-change actions**. It does not render `PendingScreen`.

What it renders (inside the shared `Page` primitive):

- Title "Share Certificates", subtitle "Manage issued, pending, duplicate and renewed share certificates.",
  breadcrumbs Share Capital (`#share-capital`) / Share Certificates.
- Header actions: primary button "Record Certificate" (opens the create modal) and "Export" (CSV of the
  filtered rows through `downloadCsv` from `frontend/src/utils/csv.ts`, file `share-certificates.csv`; disabled
  when no row matches).
- `StatGrid` with three `StatCard`s: "Total Certificates" (filtered row count), "Pending Signature"
  (`status === 'PENDING_SIGNATURE'`; clicking it sets the status filter) and "Duplicate / Renewed"
  (`certificate_type` is `DUPLICATE` or `RENEWED`). Each shows `-` until the list has loaded. All are computed in
  the browser from the filtered rows.
- `FilterBar` with labelled `FilterField`s: Company (entities that have a share-capital profile), Share Class
  (classes of the selected company, or all), Certificate Status (the constant `STATUSES` merged with any status
  present in the data) and a search input "Search by certificate number or shareholder..." that matches
  certificate number, holder name and folio.
- antd `Table` in a `SectionCard`, wrapped in `QueryState` (`resource="certificates"`), client-side pagination
  of 10 rows (`hideOnSinglePage`, "Showing a-b of n certificates"). Columns: Certificate Number (`LinkButton`
  to the details hash), Shareholder, Company (hidden while a company filter is set), Folio, Share Class,
  No. of Shares (`formatNumber`), Face Value (`formatINR` of the share class `face_value`), Distinctive Range,
  Issue Date (`formatDate`), Source (`source_reference_type` humanised, or "Capital transaction" when only
  `source_transaction_id` is set), Type (humanised), Status (`StatusTag`), and a row-actions dropdown.

Constants declared in the page (not enforced by the backend):

```text
STATUSES          = ISSUED, PENDING_SIGNATURE, CANCELLED, SURRENDERED
CERTIFICATE_TYPES = ORIGINAL, DUPLICATE, RENEWED, SPLIT, CONSOLIDATED
```

Actions:

- **Filters and search** narrow the already-loaded list in the browser. The list is fetched once with
  `listShareCertificates()` and no parameters, so the server-side `q`, `entity_id`, `share_class_id` and
  `status` filters are not used.
- **Row actions** (dropdown, button `aria-label` "Actions for <number>"): "Open certificate" navigates to
  `#share-certificates/<id>`; "Mark issued (signed)" calls `updateShareCertificate(id, { status: 'ISSUED' })`
  (disabled when already `ISSUED`); "Cancel certificate" calls `updateShareCertificate(id, { status:
  'CANCELLED', cancellation_date: <today> })` (disabled when already `CANCELLED`). There is no confirmation
  step and no reason field before cancelling.
- **Record Certificate** modal (antd `Form`): Company (`entity_id`, required), Member (`holder_reference_id`,
  required; options are distinct shareholders of that company from `listShareholderRegister`), Share Class
  (required; classes of that company), Certificate Number (required, not blank), Folio, No. of Shares
  (`InputNumber`, minimum 1, required), Issue Date, Distinctive From, Distinctive To, Type (default `ORIGINAL`),
  Status (default `PENDING_SIGNATURE`). On submit the page picks the first share-capital profile of the company
  as `capital_profile_id`, copies the member's register name into `holder_name`, sets
  `holder_reference_type: 'shareholder'`, formats `issue_date` as `YYYY-MM-DD` and calls
  `createShareCertificate`. If the company has no profile or the member is not found, it shows an error message
  instead of calling the API.
- After a successful create or update the page shows a success message and invalidates every query under the
  `['tenant']` key. A failed call shows a generic error message ("Check your permissions and try again" /
  "The number may already be in use"); the server `detail` is not displayed.

---

## 4. Screen: Share Certificate details

File: `frontend/src/pages/share-certificates/ShareCertificateDetailsPage.tsx`.
Status: **wired to the API, read-only**. It does not render `PendingScreen`.

What it renders:

- `Page` with the certificate number as title and breadcrumbs Share Capital (`#share-capital`) / Share
  Certificates (`#share-certificates`) / certificate number.
- A raw antd `Tag` (blue) with `certificate_type` and a raw `Tag` with `status` (green when `ISSUED`).
- antd `Card` "Certificate Details" with `Descriptions` (3 columns): Holder, Folio, Number of Shares,
  Distinctive From, Distinctive To, Issue Date, Cancellation Date, Source Type (`source_reference_type`),
  Source Reference (`source_reference_id`), Document Reference. Empty values show `-`; values are the raw API
  strings (no `formatDate` / `formatNumber`).
- antd `Card` "Activity History" with a `Table` (page size 8): Event, From, To, Event At, Reference Type,
  Reference, Notes.

Not rendered although returned by the API: `entity_id`, `capital_profile_id`, `share_class_id`,
`holder_reference_type`, `holder_reference_id`, `source_transaction_id`, `notes`.

The "Event At" column shows `event_at`, which the server leaves null on the automatic
`CERTIFICATE_CREATED` and `STATUS_CHANGED` rows; `created_at` is not part of the history response.

There is no action, form or mutation on this screen.

---

## 5. API calls

Client: `frontend/src/api/shareCertificates.ts`, over the shared axios instance `apiClient`
(`frontend/src/api/client.ts`), which attaches `Authorization: Bearer` and `X-Tenant-ID` from the auth and
tenant stores and retries once after a token refresh on 401.

| Function | HTTP call | Used by |
|---|---|---|
| `listShareCertificates(params?)` | `GET /api/v1/share-certificates` with optional `q`, `entity_id`, `share_class_id`, `status` | dashboard (called without parameters) |
| `getShareCertificate(certificateId)` | `GET /api/v1/share-certificates/{id}` | details |
| `listShareCertificateHistory(certificateId)` | `GET /api/v1/share-certificates/{id}/history` | details |
| `createShareCertificate(payload)` | `POST /api/v1/share-certificates` | dashboard, Record Certificate modal |
| `updateShareCertificate(certificateId, payload)` | `PATCH /api/v1/share-certificates/{id}` with a subset of `folio_number`, `cancellation_date`, `certificate_type`, `status`, `document_reference`, `notes` | dashboard row actions |

Types exported: `ShareCertificate` (21 fields, `number_of_shares` typed `string`), `ShareCertificateHistory`
(9 fields) and `ShareCertificatePayload` (create body; it has no `cancellation_date`). There is no client function
for `POST /share-certificates/{id}/history`.

The dashboard also reads data owned by other batches: `listEntities` (`frontend/src/api/entities.ts`),
`listShareCapital` and `listAllShareClasses` (`frontend/src/api/shareCapital.ts`, PR-027) and
`listShareholderRegister` (`frontend/src/api/shareholders.ts`, PR-010).

---

## 6. State and caching

- Dashboard: five TanStack queries through `useTenantQuery` (`frontend/src/hooks/useTenantQuery.ts`), keyed
  `['share-certificates']`, `['share-capital']`, `['share-classes']`, `['shareholders', 'register']` and
  `['entities']`; the hook prefixes each key with `['tenant', tenantId]`, so switching organisation refetches.
  Filter, search and modal state are local `useState`.
- Details: React `useState` + `useEffect` calling the client functions directly; reloads when `certificateId`
  changes. It does not use `useTenantQuery`, so it is not cached and is not invalidated by dashboard mutations.

---

## 7. Loading, empty and error states as built

| State | Dashboard | Details |
|---|---|---|
| Loading | `QueryState` skeleton for the certificates query; stat cards show `-` | antd `Skeleton` until the certificate arrives |
| Empty | table text "No certificates recorded yet", or "No certificates match these filters" when filters exclude every row | history table default empty placeholder |
| Error | `QueryState` alert "Could not load certificates." with Retry for the certificates query; mutation failures show a message toast | none; a rejected request is not caught and the skeleton stays |

`QueryState` covers only the certificates query; a failure of the entities, profiles, classes or register
query leaves the related selects and columns empty without an error. The PR-058 report (generated
2026-10-03) records a Low `ERROR_STATE` finding on the details page.

---

## 8. Permission-aware UI as built

None. `frontend/src/app/permissions.ts` is a placeholder and neither page makes a role check. Every member
sees "Record Certificate", "Mark issued" and "Cancel certificate"; a member without `owner` / `admin` /
`superuser` role receives 403 from the API, which the dashboard reports as a generic error message.
Target: actions hidden or disabled according to the caller's permissions.

---

## 9. Mapping to mock screens

Mock: `specs/mockscreens/05-share-capital/5.3 share-certificates.png`;
prompt: [share-certificates.md](../mockscreens/prompts/05-share-capital/share-certificates.md).
`DESIGN.md` classifies it as a list screen and notes that this mock uses an alternate shell that must not be reproduced.

| Mock element | As built |
|---|---|
| Breadcrumb Share Capital / Share Certificates, subtitle | `Page` breadcrumbs and subtitle |
| Buttons: Generate Certificate, Print Certificate, Issue Duplicate, Renew Certificate, View History | "Record Certificate" and "Export" only; history is on the details screen |
| Cards: Total Certificates, Pending Signature, Duplicate / Renewed (with trend) | same three cards, no trend |
| Filters: Company, Share Class, Certificate Status, search | all four, applied in the browser |
| Columns: Certificate Number, Shareholder, Folio, Share Class, Number of Shares, Face Value, Distinctive Range, Issue Date, Signatories, Allotment / Transfer Source, Status, Print Availability, Actions | all except Signatories and Print Availability; Company and Type added |
| Statuses: Issued, Pending Signature, Duplicate, Renewed, Cancelled | statuses `ISSUED`, `PENDING_SIGNATURE`, `CANCELLED`, `SURRENDERED`; Duplicate / Renewed are certificate types, not statuses |
| Row actions: view, print, history, more | open, mark issued, cancel |
| Server pagination "Showing 1 to 10 of 248" | client-side pagination over the full list |

There is no mock for the details screen.

---

## 10. Design-system usage

`DESIGN.md` is the source of truth for layout, tokens and components.

- Dashboard: built on the shared primitives `Page`, `StatGrid`, `StatCard`, `FilterBar`, `FilterField`,
  `SectionCard`, `QueryState`, `StatusTag` and `LinkButton` from `frontend/src/components/ui/`, the `pr-table-wrap`
  class, and `formatDate`, `formatINR`, `formatNumber`, `humanize` from `frontend/src/utils/format.ts`.
- Details: uses `Page` only; the body uses raw antd `Card`, `Descriptions` and `Tag` instead of `SectionCard`,
  `KeyValueGrid` and `StatusTag`, a plain table instead of `ActivityList`, and unformatted dates and quantities.

Target: rebuild the details screen on `SectionCard`, `KeyValueGrid`, `StatusTag`, `ActivityList` and `QueryState`.

---

## 11. Accessibility and responsive notes

- Certificate numbers are `LinkButton`s (`<button type="button">`), so they are keyboard reachable.
- Filters are wrapped in `<label>` elements with visible label text; the search icon is `aria-hidden`.
- The row-actions button carries an `aria-label`.
- Status is conveyed by tag colour plus text, so it does not depend on colour alone.
- The table sits in `pr-table-wrap`; the details `Descriptions` grid is fixed at 3 columns.
- PR-058 records a Low `RAW_IDENTIFIER` finding on the dashboard for `{row.id}`; the identifier is used in the
  navigation hash, not displayed as text.

---

## 12. Gaps against target

1. No generate, print, duplicate or renew action; cancel is a bare status PATCH with no confirmation or reason.
2. Filters and summary cards work on the full list in the browser; they stop being meaningful once the list
   is paginated on the server.
3. Signatories and print availability are not shown in the list.
4. The create modal picks the first share-capital profile of the company and offers every class of the company
   regardless of profile; when a company has more than one profile, `validate_links` rejects a class of another
   profile with 400 (static reading).
5. The details screen omits share class, entity, holder reference, source transaction and notes, has no link to
   the holder (PR-010) or the source transaction (PR-027), and has no error state.
6. The details screen does not use the shared `ui` primitives, formatting helpers or `useTenantQuery`.
7. No permission-aware rendering.
8. No component test or Playwright spec covers either screen; `frontend/src/app/routes.test.tsx` only checks that the
   sidebar hash `#share-certificates` resolves to its own page.
