# Health & Medical (11.00 - 11.21) mockscreen wiring audit

Domain slug `health`, workspace type `HEALTH_MEDICAL`. Backend package `backend/app/modules/health_screens/`,
frontend `frontend/web/src/domains/health/`, migration `20261008_health_screens.py` (`revision = "health_0001"`,
`down_revision = "20260927_0030"`).

## 1. Mock list vs what existed

The legacy `health_medical` module (tables `health_*`, routes `/health/workspaces/{id}/<resource>`, page
`modules/health-medical/HealthMedicalPage.tsx` with 11 tabs: overview, appointments, providers, medicines,
vaccinations, vitals, labs, scans, history, insurance, documents) covers a thin metadata subset. None of the
mocks' columns (patient, specialty, dosage, refill date, reminder time, severity, result flag, claims, ...),
KPI cards, side panels, goals, symptoms, conditions, allergies, prescriptions, procedures UI, family, settings or
timeline aggregation existed, and 12 of the 23 screens had no tab at all.

| Mock | Screen | Module key (URL) | Before | Now |
|---|---|---|---|---|
| 11.00 | Overview | `overview` | legacy summary list | rebuilt (aggregate endpoint) |
| 11.01 | Appointments | `appointments` | legacy simple list | rebuilt, calendar + agenda tab |
| 11.02 | Medicines | `medicines` | legacy list | rebuilt (refill tracker, history, reminders) |
| 11.03 | Reports | `scans` (legacy key reused, label "Reports") | scans only | rebuilt (8 report types) |
| 11.04 | Doctors | `providers` (legacy key reused, label "Doctors") | legacy list | rebuilt |
| 11.05 | Health Goals | `health-goals` | missing | new (goals + goal logs, weight trend, weekly bars) |
| 11.06 | Insurance | `insurance` | legacy list | rebuilt (policies, claims, dependants, coverage donut) |
| 11.07 | Symptoms & Health Log | `symptoms` | missing | new |
| 11.08 | Vitals | `vitals` | legacy list | rebuilt (latest-per-type cards, trends) |
| 11.09 | Lab Tests | `labs` (legacy key reused) | lab reports | rebuilt |
| 11.10 | Conditions | `conditions` | missing | new |
| 11.11 | Allergies | `allergies` | missing | new |
| 11.12 | Vaccinations | `vaccinations` | legacy list | rebuilt |
| 11.13 | Prescriptions | `prescriptions` | merged into medicines | new |
| 11.13 | Procedures & Surgeries | `procedures` | API only, no tab | new |
| 11.14 | Medical History | `history` (legacy key reused) | legacy list | rebuilt on the timeline aggregate |
| 11.15 | Family Health | `family-health` | family-history API, no tab | new |
| 11.16 | Emergency Information | `emergency-info` | API only, no tab | new |
| 11.17 | Documents | `documents` | legacy list | rebuilt (+ storage summary) |
| 11.18 | Bills & Expenses | `bills-expenses` | API only, no tab | new |
| 11.19 | Reminders & Alerts | `reminders-alerts` | API only, no tab | new |
| 11.20 | Health Timeline | `timeline` | API only, no tab | new |
| 11.21 | Settings | `settings` | missing | new |

All 23 screens are implemented. Legacy tab keys are re-used with `override: true` so no duplicate tabs appear
(`providers` -> Doctors, `scans` -> Reports, `labs` -> Lab Tests, `history` -> Medical History); tab `order` follows
the mock tab strip (Overview, Appointments, Medicines, Reports, Doctors, Health Goals, Insurance, then the "More" group).

## 2. Design decisions

* New self-contained tables (`health_hub_*`, 26) with the exact mock columns instead of bending the legacy
  `health_*` tables; the legacy module, tables and routes are untouched (route-collision test included). Legacy rows
  are NOT migrated into the new tables (integrator decision: leave, or write a data migration).
* Routes live under `/health/workspaces/{workspace_id}/hub/...` so they never collide with legacy paths.
* All 26 resources use the shared `build_crud_router` (permission `health.<resource>.read|manage`, audit, soft delete,
  optimistic `version`, RLS via `screen_table`). Four hand-written read endpoints add aggregates.
* Pages are driven by react-query against these endpoints only; no static record arrays. KPI cards, donuts and side
  cards are computed from the first 200 records of the resource (the server page limit); the tables are server paged.
  Overview, timeline, bills and documents figures come from server aggregates.
* Wellness figures (active days, avg sleep/steps/water, goal completion) are derived only from logged goal entries and
  goals - nothing is invented.
* Backend model/schema/catalog/migration and `frontend/web/src/domains/health/generated.ts` were generated from one spec
  (their headers say GENERATED); they are plain checked-in code and can be edited by hand.

## 3. Endpoints (all under `/health/workspaces/{workspace_id}/hub`)

CRUD (`GET ?q&sort&limit&offset&<filters>`, `POST`, `GET /stats`, `GET|PATCH|DELETE /{id}`, `POST /{id}/restore`) for:
`appointments, medicines, reports, doctors, goals, goal-logs, insurance-policies, insurance-claims, family-members,
family-records, symptoms, vitals, lab-tests, conditions, allergies, vaccinations, prescriptions, procedures,
history-events, emergency-contacts, emergency-profile, documents, bills, reminders, settings, sharing-permissions`.

Aggregates (GET): `/overview`, `/timeline?q&kind&date_from&date_to&limit&offset`, `/bills-summary?date_from&date_to`,
`/documents-summary`. Permission `health.overview.read` for overview/timeline; the bills/documents summaries use the
resource read key. Workspace type guard `HEALTH_MEDICAL` everywhere. 26 x 7 + 4 = 186 routes.

Permissions registered by the migration (read/create/update/delete/manage each): appointment, medicine, report, doctor,
goal, goal_log, insurance, claim, family_member, family_record, symptom, vital, lab_test, condition, allergy,
vaccination, prescription, procedure, history, emergency, document, bill, reminder, setting, sharing, overview
(several names overlap the legacy keys; the insert is idempotent).

## 4. Skipped / simplified (and why)

* Real file upload: the mocks' file columns are stored as metadata (file name, type, size, optional URL). Wiring to the
  shared Files/Documents platform is not done.
* Appointments / Lab tests "Calendar View" tab is an agenda grouped by day (the mini calendar is on the side card).
* Not implemented in Settings > Data Management: Import Data, Manage Connected Apps, Delete Health Data (no backend
  for them). Export My Data (client side JSON of every hub resource) and a cache refresh are provided.
* "Health Tips"/quote cards and the 5 GB storage quota bar of the mocks are omitted (no data source). Storage shows the
  real used size.
* Today's schedule checkbox persists only for reminders (there is no per-dose log table); appointments are read-only.
* Family Health member cards are informational (they do not filter the table); use the member filter instead.
* Settings values are stored but not yet consumed by other screens (units/reminder defaults are preferences only).

## 5. Integrator requests (shared files)

1. **`domains/kit/FormDrawer.tsx` bug (affects every domain):** `FieldInput` ignores the `id/value/onChange`
   (`checked` for switches) that antd `Form.Item` injects into its child, so create/edit drawers never receive typed
   values ("X is required" on submit). Fix: accept the injected props and spread them on the antd control
   (`function FieldInput({ field, editing, ...injected })` and `<Input {...injected} .../>` etc.). To keep this domain
   working without touching the kit it ships its own fixed copies: `domains/health/HubFormDrawer.tsx` and
   `domains/health/HubTable.tsx` (a copy of `ResourcePage` that also invalidates the `["health", workspaceId]`
   aggregates after writes). Once the kit is fixed these two files can be deleted and the imports switched back.
2. `alembic merge` of all `*_0001` heads (this domain adds head `health_0001`).
3. Review `domains/` registrations for duplicate keys in the `health` section (first registration wins).
4. The backend venv lacks `cryptography`, so `from app.main import app` fails in this environment (pre-existing, not
   related to this domain); verification used the router/test-client layers instead.

## 6. Tests and checks run

* `backend/tests/test_health_screens.py` (13 tests): route table for all 26 resources + 4 aggregates, no duplicate or
  legacy route collision, permission keys registered in the migration, model/catalog consistency, create/update schema
  validation (defaults, enums, extra fields, null handling), 422 contract through `build_test_client`, goal progress,
  wellness summary, timeline merge/sort/filter/count with a stubbed session. Result: 13 passed.
* `python -m alembic upgrade 20260927_0030:health_0001 --sql` generates all 26 tables, RLS policies and the unique
  partial index for settings.
* Frontend: `tsc -p tsconfig.app.json --noEmit` reports 0 errors in `src/domains/health`.
* Browser check with a temporary mocked-API harness (Playwright + Chromium, removed afterwards): all 23 screens render
  with no console/page errors; create drawer POST, tab/agenda switch, settings upsert, reminder "Mark Done" PATCH and
  emergency profile PATCH verified.

## 7. Visual fidelity pass (2026-10-22)

Implementation status: built (frontend only, no backend or migration changes). Page bodies of all 23 Health &
Medical screens (11.00-11.21) were reworked to follow the mock PNGs; every API call, mutation and route is unchanged.

* New presentation blocks in `frontend/web/src/domains/health/hfx.tsx` (prefix `hx-`): `HKpis` (tinted KPI tile, icon
  square, value above label, trend line with arrow / alert / check icon), `HIcon`, `HQuickGrid` / `QuickTiles` /
  `CreateDrawer` (tile quick actions that open a hub create drawer), `MoreMenu` (row and card "..." menus).
  `hvisual.ts` maps quick-action labels to lucide icons; `blocks.tsx` gains `TrailRow` (activity trail rows).
* `HubList` / `HubTable`: duplicate in-body page heading removed (the shell header shows it), page gutter added,
  sub-tabs with icons sit in the card header next to the create button, search input with icon, Edit / Delete moved
  into a "..." row menu, "Showing a-b of n <noun>" pagination with page size, no `scroll x: max-content` (columns fit
  and text wraps; pills stay on one line), detail panel shows the first record until a row is clicked.
* `QuickActions` / `QuickCreate` / `ModLink` render as tinted icon tiles inside a Quick Actions card.
* Bespoke layouts: Overview (3-column grid, schedule and appointment rows with icon tiles), Health Goals (goal
  cards, today's goals, category cards), Insurance (claims stat strip, full-width claims table, coverage donut in
  rupees), Emergency Information (3-column card grid), Family Health (member cards), Medical History / Health
  Timeline (kind icons, file chips, summary rows with View), Settings (icon section headers, sharing rows with an
  inline access-level picker that PATCHes `access_level`, data-management rows).
* `fmtDate` uses non-breaking spaces so dates stay on one line in table cells.
* Goals: a goal's current value only comes from a log in the same unit (a steps log no longer feeds a days goal).

Not shown (no data in the API): mock decorative quotes, row checkboxes (no bulk actions), "Sync with Calendar",
download / share actions without a file URL, avatar photos.
