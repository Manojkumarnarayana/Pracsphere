# PR-033-mca-integration — FRONTEND.md

## 1. Purpose

The MCA integration and MCA intelligence screens as they exist in `frontend/src` on 2026-10-03, mapped against mocks `22.2 mca-integration.png`, `15.2 mca-intelligence-dashboard.png` and `15.1 company-master-lookup.png`. The public-documents screens are in [PR-034](../PR-034-public-documents/FRONTEND.md). The intelligence screens were checked with a mocked API (screenshots), not against a live backend.

---

## 2. Routes and navigation

| Hash | Component | State |
|---|---|---|
| `#mca-integration` | `McaIntegrationDashboardPage` | Partial (read-only, legacy layout) |
| `#mca-integration/<id>` | `McaSyncDetailsPage` | Partial (read-only) |
| `#mca-intelligence` | `McaIntelligenceDashboardPage` | Built |
| `#mca-intelligence/company-lookup` | `CompanyMasterLookupPage`; `?entity=<id>` selects the company | Built |

Sidebar: "MCA Integration" under Integrations; group "MCA Intelligence" with Dashboard, Company Master Lookup, Public Documents, Public Documents Report.

---

## 3. API clients

- `frontend/src/api/mcaIntegration.ts`: connections, sync jobs, snapshots, history (reads only).
- `frontend/src/api/mcaIntelligence.ts` (new): `listMcaSyncStates(params?)` → `GET /api/v1/mca-intelligence/sync-states` (sync status, last sync, error, whether a snapshot is held and the master fields that differ from it).
- Reused: `companyMaster.ts` (profile, office history), `directorsKmp.ts` (appointments, people, compliance statuses), `filings.ts`, `statutoryRegisters.ts` (CHG-7 entries), `entities.ts`.

---

## 4. Screens

### 4.1 MCA Intelligence Dashboard (mock 15.2)

- States plainly that every figure comes from data already synced and nothing calls the MCA portal.
- Filters entity and sync status. Cards: entities synced (of total), changes detected (fields and entities), KYC issues (directors whose DIR-3 KYC status is not filed), sync errors (with never-synced count).
- Quick lookups: Company Lookup, Director Lookup (`#directors`), DIR-3 KYC Check, Charges (`#registers/chg-7`), Check SRN (`#filings`), MCA Sync Jobs.
- Charts: sync jobs per month by outcome (six months), master-data differences by field, sync status summary.
- Tables: master-data differences with a Review link to `#entities/<id>/mca-comparison`; latest filings with an SRN; companies requiring attention (sync failed, fields differ, never synced); director KYC donut.
- Not built: alert feed, "recent lookups" (lookups are not logged), trend chips.

### 4.2 Company Master Lookup (mock 15.1)

- Search by CIN, LLPIN or name over the companies held in PracROC; the page says a live MCA lookup is not connected.
- For the chosen company: header with status, type and ROC; cards directors (current appointments), open charges (CHG-7 entries not satisfied), filings (with the last date); company details from the entity and company profile; source information (sync status, last sync, source, snapshot, last error, whether fields differ, with Compare); directors / signatories; charges; latest filings with SRN links; registered office history.
- Actions: Compare with MCA Data (`#entities/<id>/mca-comparison`), Public Documents (`#mca-intelligence/public-documents?entity=<id>`), Open Entity.
- Not built: Import to PracROC and Refresh Lookup (no adapter), Track for Updates.

### 4.3 MCA Integration dashboard and sync details

Unchanged read-only screens (see README known gaps).

---

## 5. State and caching

`useTenantQuery` keys `['mca-intelligence', 'sync-states']` (and per entity), `['mca', 'sync-jobs']`, `['filings', 'list']`, `['directors-kmp', ...]`, `['registers', 'entries', 'CHG-7', entityId]`, `['company-master', entityId, ...]`, `['entities', entityId]`. The lookup selection lives in the URL. Missing company profile or office history (404) is treated as empty.

---

## 6. Loading, empty and error states

`QueryState` on every panel; empty text such as "PracROC matches the last MCA snapshot for every synced entity" and "No charges in the register". The MCA integration pages still have no error state.

---

## 7. Permission-aware UI

Read-only screens; no role gating needed. Accepting MCA values happens on the comparison page, which is reviewed per field.

---

## 8. Mapping to mock screens

| Mock | Route | Coverage |
|---|---|---|
| `15.2 mca-intelligence-dashboard.png` | `#mca-intelligence` | Built from synced data; alerts and recent lookups omitted |
| `15.1 company-master-lookup.png` | `#mca-intelligence/company-lookup` | Built over PracROC data; live lookup, import and refresh omitted |
| `22.2 mca-integration.png` | `#mca-integration` | Partial, unchanged |

---

## 9. Design-system usage and accessibility

`Page`, `StatCard`, `SectionCard` / `CardLink`, `FilterBar`, `DonutChart`, `KeyValueGrid`, `StatusTag` (NOT_SYNCED tone added), `QueryState`; recharts `BarChart`. Quick-lookup tiles are buttons; the company search select has an `aria-label`.

---

## 10. Responsiveness

Header stat cards wrap below the company name on narrow screens (`flex: 1 1 560px` container); tables sit in `.pr-table-wrap`.

---

## 11. Gaps against target

1. No MCA adapter: lookups, refresh and import need one.
2. MCA integration screens are still the legacy read-only layout.
3. No component tests; route resolution is covered by `routes.test.tsx`.
