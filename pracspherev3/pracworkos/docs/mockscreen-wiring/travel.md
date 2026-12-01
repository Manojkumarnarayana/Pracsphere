# Travel workspace wiring audit (mockscreens 18.00 - 18.30)

Domain slug `travel`; backend package `app/modules/travel_screens`; frontend `frontend/web/src/domains/travel`;
migration `travel_0001` (`backend/migrations/versions/20261008_travel_screens.py`, down_revision `20260927_0030`).

## Before (legacy)

Legacy `travel_workspace` module (untouched): trips, travelers, itinerary, transport, accommodation, travel-documents,
visa-entry, packing, budget-expenses, finance-references, insurance, contacts-places, notes (mostly list + create only,
no soft delete/update/delete, no organization_id/RLS in its tables). Legacy page `modules/travel/TravelPage.tsx` rendered
card lists for overview/trips/itinerary/transport/accommodation and a placeholder note for everything else. Legacy tabs:
Overview, Trips, Itinerary, Transport, Accommodation, Travel Documents, Packing & Tasks, Budget & Expenses, Insurance.

Decision: new richer, tenant-isolated tables (soft delete, optimistic version, audit, RLS) under new URL names; legacy
tables/routes stay as they are (no data migration). Legacy tab keys that map to a mock are overridden by the new pages.

## Mock list vs implementation

| Mock | Tab key | Implementation |
|---|---|---|
| 18.00 Overview | overview (override) | `GET dashboard`: KPI cards, upcoming trips, recent bookings, expense breakdown, top destinations, checklist preview, quick actions |
| 18.01 Trips | trips (override) | CRUD `trip-plans`, status/purpose filters, KPI cards, detail drawer (travellers, linked bookings) |
| 18.02 Bookings | bookings | CRUD `bookings`, type tabs (flights/hotels/trains/buses/cabs/rentals/activities/other), booking-type distribution, spend |
| 18.03 Itinerary | itinerary (override) | CRUD `itinerary-entries`, trip selector, day tabs, timeline, linked bookings, KPIs |
| 18.04 Documents | documents (override) | CRUD `trip-documents`, type/status/trip/traveller filters, KPI cards |
| 18.05 Expenses | expenses | CRUD `trip-expenses`, filters, KPI cards, breakdown, "Mark reimbursed" |
| 18.06 Destinations | destinations | CRUD `destinations` + `places`; tabs Saved / Places to Visit / Previous Trips / Favourites / Research |
| 18.07 Travel Checklist | packing (override, label "Travel Checklist") | CRUD `checklist-items`, `GET checklist-progress`, per-category cards, checkbox toggle |
| 18.08 Flights | flights | view over `bookings` (group FLIGHT) with PNR/terminal/seat/baggage/flight status |
| 18.09 Hotels & Stays | accommodation (override) | view over `bookings` (group STAY) |
| 18.10 Transport | transport (override) | view over `bookings` (group TRANSPORT) |
| 18.11 Activities & Experiences | activities | view over `bookings` (group ACTIVITY) |
| 18.12 Travel Calendar | calendar | `GET calendar` (trips, bookings, itinerary, meetings, reminders, visa appointments), month grid |
| 18.13 Travellers | travellers | CRUD `travel-people` |
| 18.14 Visa & Immigration | visa | CRUD `visa-applications` |
| 18.15 Passport & IDs | passport-ids | CRUD `identity-documents` |
| 18.16 Travel Insurance | insurance (override) | CRUD `insurance-policies` + `insurance-claims` tabs |
| 18.17 Forex & Currency | forex | CRUD `forex-records` |
| 18.18 Budget | budget (override) | CRUD `budget-lines` + `GET budget-summary` (planned vs actual vs remaining) |
| 18.19 Payments & Refunds | payments | CRUD `payments`, "Mark paid / refunded" |
| 18.20 Trip Tasks | trip-tasks | CRUD `trip-tasks`, "Complete" |
| 18.21 Meetings & Business Travel | business | CRUD `business-meetings` + business-typed trip tasks + business spend |
| 18.22 Family / Group Travel | group-travel | CRUD `trip-participants` (roles, responsibilities), shared expenses, group documents |
| 18.23 Emergency Information | emergency | CRUD `emergency-info` |
| 18.24 Contacts | contacts | CRUD `directory-contacts` |
| 18.25 Reminders & Alerts | reminders | CRUD `alerts`, Done / Snooze |
| 18.26 Notes | notes | CRUD `trip-notes` |
| 18.27 Photos & Memories | memories | CRUD `memories`; gallery of entries that have a photo URL |
| 18.28 Travel History | history | `GET history` (past trips with expenses, bookings, itinerary counts) |
| 18.29 Reports | reports | `GET reports/summary?year=` (trip costs, category expenses, destination history, business travel, booking summary, travellers) |
| 18.30 Settings | settings | `GET/PUT screen-settings` (singleton per workspace) |

## Skipped / simplified (visible differences from the mocks)

* Photos/maps/hero imagery: no file upload or map; trips, destinations and memories take an image URL instead
  (assets capability not used). World map, route "View Map", and document previews are not rendered.
* "Download", "Share", "Print" buttons, scanning, receipt upload: not implemented (document/receipt fields are URL references).
* Overview "flights: N domestic, M international" split and "Expense Trend" bar chart are not shown (no data model for domestic/intl; breakdown bars are shown).
* Dashboards use CSS bars, no chart library (none is a dependency).
* The mock "More" dropdown is not available: tabs come from the shared workspace tab list (all 31 tabs are shown, ordered as in the mock).
* Legacy tabs "Packing & Tasks"/"Accommodation"/"Budget & Expenses" keys are reused (labels replaced) to avoid duplicate tabs.
* Document/ID numbers are stored as user-provided masked references only. Visa notes carry a "verify with official sources" hint (no eligibility guarantees).
* Update-time link changes (e.g. changing `trip_id` on PATCH) are enforced by composite FKs; the friendly 422 guard runs on create. A violating PATCH surfaces as a DB error.
* Duplicate trip participant / duplicate (trip, category) budget line hit partial unique indexes (surface as a conflict error from the DB).

## Endpoints (all under `/api/v1/travel/workspaces/{workspace_id}`, TRAVEL workspaces only)

CRUD (list, create, `/stats`, get, patch, delete, restore) for: `trip-plans`, `bookings`, `itinerary-entries`,
`trip-documents`, `trip-expenses`, `destinations`, `places`, `checklist-items`, `travel-people`, `trip-participants`,
`visa-applications`, `identity-documents`, `insurance-policies`, `insurance-claims`, `forex-records`, `budget-lines`,
`payments`, `trip-tasks`, `business-meetings`, `emergency-info`, `directory-contacts`, `alerts`, `trip-notes`, `memories`.
Custom: `GET dashboard`, `GET calendar`, `GET budget-summary`, `GET checklist-progress`, `GET history`,
`GET reports/summary`, `GET|PUT screen-settings`. No path collides with the legacy `travel_workspace` routes
(`overview, trips, travelers, itinerary, transport, accommodation, travel-documents, visa-entry, packing, budget-expenses,
finance-references, insurance, contacts-places, notes`).

Permissions: `travel.<resource>.{read,create,update,delete,manage}` for every resource above plus `travel.setting.*`
(registered in the migration; reads use `.read`, writes `.manage`; custom reports/dashboard use `travel.trip_plan.read`).

## Migration

`travel_0001` creates 25 tables (24 resources + `travel_screen_settings`) via `screen_table` (org id GUC default, RLS,
workspace/org composite FK). Parent links (trip, traveller, booking, destination, policy) use composite FKs
`(link_id, workspace_id)` so a link can only point inside the same workspace. Partial unique indexes: participants (trip, traveller),
budget lines (trip, category). Offline SQL (`alembic upgrade 20260927_0030:travel_0001 --sql`) verified.
The files `models.py`, `schemas.py`, `resources.py`, the migration and `frontend/web/.../generated.ts` are generated from one spec;
hand-edit the generator output only together with the others.

## Tests

`backend/tests/test_travel_screens.py` (19 tests: route table, no legacy collisions, 422 validation, derived booking group,
null stripping, link guard, settings defaults, migration identity/permissions/table ordering). Frontend: `tsc -b` adds 0 errors (total stays 287).

## Integrator requests

* Run `alembic merge heads` (this domain adds head `travel_0001`).
* Optional: in `workspaces/navigation.ts` the legacy `TRAVEL_MODULES` could be replaced by the mock tab list
  (Overview, Trips, Bookings, Itinerary, Documents, Expenses, Destinations, Travel Checklist + "More" dropdown); until then the registry
  `order` values reproduce the mock order and all 31 tabs show.
* Legacy `modules/travel/TravelPage.tsx` and `travel_workspace` endpoints are now unused by the Travel tabs (kept for the legacy overview integrations).

## Visual fidelity pass (2026-10-22)

Every Travel screen was compared with its mock (`mockscreens/18.*.png`) and reworked. Frontend only; no backend,
migration or seed changes.

### Implementation status

* Shared building blocks live in `domains/travel/ui.tsx` (soft status pills, tinted category tags, avatars and avatar
  stacks, icon tiles, `Panel`, `DonutCard`, `Bars`, `ActivityList`, `DetailPanel`, `Cover`, `ActionsMenu`, time helpers).
  KPI tiles and quick-action tiles reuse `domains/jobs/fx.tsx`; donut and banner reuse `global-productivity/shellUi.tsx`.
* `TravelList` (`shared.tsx`) no longer wraps the kit `ResourcePage`. It renders the mock register anatomy: KPI row,
  table card with title, subtitle and create button, search, status chips, "All ..." filter selects, a table that fits its
  column (no `max-content` scroll), a "..." row menu (custom actions, Edit, Delete), an optional right-hand record panel for
  the selected row and an optional row of bottom cards. All list, create, edit, delete and stats calls are unchanged.
* Bespoke pages: Overview (`Overview.tsx`), Trips (`Trips.tsx`), Bookings with type tabs (`Bookings.tsx`), Flights,
  Hotels & Stays, Transport and Activities (`Reservations.tsx`), Documents and Expenses (`DocsExpenses.tsx`),
  Destinations with sub-tabs (`Destinations.tsx`), Travel Checklist with category tabs (`Checklist.tsx`), Itinerary and
  Travel Calendar (`Planner.tsx`), Travellers and Visa (`People.tsx`), Passport & IDs, Insurance, Forex, Payments,
  Trip Tasks, Meetings & Business Travel, Emergency, Contacts, Reminders, Notes and Photos & Memories (`Registers.tsx`),
  Budget (`Budget.tsx`), Family / Group Travel, Travel History, Reports and Settings (`More.tsx`). `Screens.tsx` was removed.
* All Travel modules are now registered with `override: true`. Before, Bookings (and any other key that also exists in the
  legacy TRAVEL tab list) rendered the legacy placeholder page instead of the registered screen.
* Numbers shown on the pages are counted from rows the API returns (for example "new this month" from `created_at`,
  "days left" from expiry dates, recent activity from `updated_at`); nothing is hard-coded.

### Mock elements left out (no data in the API or seed)

* Destination and hotel photos: rows have no image URLs in the seed, so covers are colour gradients with an icon.
* World / trip maps (Destinations, Travel History): no coordinates in the model; replaced by a destination status donut
  and a top-destinations ranking.
* Week and Day calendar views (Month and List are built); calendar "Recent events" uses the visible month range only.
* Forex card visuals (card number, validity) and live exchange rates: no forex-card model.
* Insurance coverage line items (medical, baggage ...): the model has a free-text coverage summary only.
* Expense receipts and document previews: only a URL field exists; the buttons open it when set and are disabled otherwise.
* Travel Preferences in Settings (seat, meal, class, airlines, frequent flyer numbers): not part of the settings model;
  seat and meal preferences are per traveller on the Travellers screen.
* Shared albums, photo counts per album and "Export report" / "Generate" actions: no API.
* Deltas versus the previous period on most KPI tiles (only expense month-over-month is computed).
* Mock 18.10 (Transport) actually shows an Activities & Experiences screen; Transport follows the shared register anatomy.

### Known shell issues seen during the pass (not Travel code)

* When a long "More" tab is active (for example "Meetings & Business Travel"), the shell tab strip widens the page and
  adds a horizontal scrollbar.
