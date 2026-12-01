# Assets & Property

Status: As-built (SPEC-033, 2026-10-08)

## 1. Purpose and source of truth (code paths)

The Assets & Property workspace (workspace type `ASSETS_PROPERTY`) was rebuilt on 2026-10-08 from mock screens 16.00 to 16.30 as a declarative, spec-driven package. One resource list drives models, schemas, CRUD routes, aggregates and the migration.

| Layer | Path |
|---|---|
| Resource spec (single source for all 29 resources) | `backend/app/modules/assets_screens/spec.py` |
| Models (generated from spec) | `backend/app/modules/assets_screens/models.py` |
| Schemas (generated from spec) | `backend/app/modules/assets_screens/schemas.py` |
| Router (CRUD + aggregate endpoints) | `backend/app/modules/assets_screens/router.py` |
| Aggregations | `backend/app/modules/assets_screens/aggregates.py` |
| Migration | `backend/migrations/versions/20261008_assets_screens.py` (revision `assets_0001`, down_revision `20260927_0030`) |
| Frontend registration | `frontend/web/src/domains/assets/index.ts` |
| Frontend screens | `ScreenFactory.tsx`, `configs.ts`, `OverviewPage.tsx`, `ReportsPage.tsx`, `SettingsPage.tsx`, `charts.tsx`, `api.ts` in `frontend/web/src/domains/assets/` |
| Wiring audit (informational) | `docs/mockscreen-wiring/assets.md` |
| Legacy module (still present, no longer fed by the UI) | `backend/app/modules/assets_property/` (prefix `/assets-property/workspaces/{workspace_id}`, tables `asset_*`) |

The package has no `service.py` and no `constants.py`; all behaviour is in `spec.py`, `aggregates.py` and the shared CRUD kit (`app/shared/crud`).

## 2. Scope model

- Workspace-scoped. Every table carries `workspace_id NOT NULL` and a DB-level `organization_id` (GUC default, RLS enforced) through `WorkspaceScreenMixin` and the `screen_table(..., scope="workspace")` migration helper.
- All routes are guarded by `workspace_types=("ASSETS_PROPERTY",)`; a workspace of another type is rejected by the CRUD kit.
- URL prefix: `/api/v1/assets/workspaces/{workspace_id}`.
- Common columns on every table (added by the helper, not declared in spec): `id`, `created_at`, `updated_at`, `version` (optimistic lock), `deleted_at`, `deleted_by_user_id`, `created_by_user_id`, `updated_by_user_id`, `workspace_id`, `organization_id`.
- Rows are soft-deleted; `include_deleted` and `POST /{id}/restore` are provided by the kit. All aggregates exclude soft-deleted rows.
- Cross references between records (property, unit, tenant, vendor, subject) are free-text names (`property_name`, `tenant_name`, `target_name`, `subject_name`, `linked_to`, `related_to`), not foreign keys.

## 3. Screens and routes

Frontend route shape: `/workspaces/:id/<tab key>`. Registration `sectionKey: "assets"` in `domains/assets/index.ts`. Tabs are ordered by the `order` value below. "override" means the registered page replaces the legacy page of the same key.

| Tab key | Label | Order | Override | Backend path | Page |
|---|---|---|---|---|---|
| `overview` | Overview | 0 | yes | `overview-data` | `OverviewPage` |
| `properties` | Properties | 10 | yes | `properties` | generic screen |
| `assets` | Assets | 20 | no (new) | `assets` | generic screen |
| `maintenance` | Maintenance | 30 | yes | `maintenance` | generic screen |
| `documents` | Documents | 40 | yes | `documents` | generic screen |
| `investments` | Investments | 50 | no | `investments` | generic screen |
| `tenants` | Tenants | 60 | no | `tenants` | generic screen |
| `expenses` | Expenses | 70 | no | `expenses` | generic screen |
| `reports` | Reports | 80 | no | `report-insights`, `reports` | `ReportsPage` |
| `rent-income` | Rent & Income | 110 | no | `rent-payments` | generic screen |
| `leases` | Leases & Agreements | 120 | no | `leases` | generic screen |
| `units` | Property Units | 130 | no | `units` | generic screen |
| `ownership` | Ownership & Title | 140 | yes | `ownership-titles` | generic screen |
| `valuations` | Valuations | 150 | yes | `valuations` | generic screen |
| `loans` | Loans & Mortgages | 160 | no | `loans` | generic screen |
| `insurance` | Insurance | 170 | yes | `insurance-policies` | generic screen |
| `dues` | Property Tax & Statutory Dues | 180 | no | `statutory-dues` | generic screen |
| `utilities` | Utilities | 190 | no | `utilities` | generic screen |
| `vendors` | Vendors & Service Providers | 200 | no | `vendors` | generic screen |
| `inspections` | Inspections | 210 | no | `inspections` | generic screen |
| `inventory` | Inventory | 220 | no | `inventory` | generic screen |
| `renovations` | Renovations & Projects | 230 | no | `renovations` | generic screen |
| `acquisitions` | Purchase / Acquisition | 240 | no | `acquisitions` | generic screen |
| `disposals` | Sale / Disposal | 250 | no | `disposals` | generic screen |
| `due-diligence` | Due Diligence | 260 | no | `due-diligence` | generic screen |
| `contacts` | Contacts | 270 | no | `contacts` | generic screen |
| `reminders` | Reminders & Alerts | 280 | no | `reminders` | generic screen |
| `goals` | Goals | 290 | no | `goals` | generic screen |
| `activity` | Activity History | 300 | no | `activities` | generic screen |
| `settings` | Settings | 400 | no | `settings-items` | `SettingsPage` |

Legacy tabs: `frontend/web/src/workspaces/navigation.ts` `ASSET_MODULES` still lists `vehicles`, `equipment`, `valuables` (no registered replacement, so those three legacy tabs still render the legacy pages, which read legacy `asset_*` tables). The seven overridden keys (overview, properties, ownership, valuations, maintenance, insurance, documents) now read the new `assetws_*` tables; legacy data in `asset_*` is not shown in them.

### Generic screen (`ScreenFactory.makeScreen`)

Every generic screen renders: a KPI card row computed from `GET summary/{path}` (plus extra summaries for Properties), the kit `ResourcePage` (search, enum filters, server-paged table, create/edit drawer, delete), side panels (donut, bars, ranked rows, value trend, upcoming list) and a read-only detail drawer opened by row click. Create and edit forms are generated from the column config; enum selects default to the first enum value. Money, percentage and integer inputs have minimum 0.

Per-screen KPI cards (all values from API aggregates):

| Screen | KPI cards |
|---|---|
| Properties | Total Properties; Total Current Value (hint: purchased at sum); Monthly Rental Income (sum of `monthly_rent`); Maintenance Pending (maintenance not COMPLETED, hint overdue count); Important Documents (document count); Goals Tracking (goal count). Panels: property value trend, properties by type, value by location |
| Assets | Total Assets; Total Asset Value; Insured/Secured (status INSURED + SECURED); Service Due (60 days); Warranty Ending (60 days); Overdue Service. Panels: by category, asset value trend (`ASSET`), upcoming service |
| Maintenance | Total; Open Requests (status OPEN); Due Next 60 Days; Overdue/Missed; Total Cost. Panels: by type, cost trend, upcoming preventive, cost by vendor |
| Documents | Total; Active; Expiring (60 days); Expired; Missing. Panels: by type, expiring soon |
| Investments | Count; Invested; Current; Overall Return = (sum current - sum invested) / sum invested * 100 |
| Tenants | Total; Active; Expiring Leases (60 days); Monthly Rent; Total Deposits; Pending Payments (payment_status DUE + OVERDUE). Panels: by status, lease expiries, rent by property |
| Expenses | Total; Paid; Pending; Overdue. Panels: by category, monthly, by property |
| Rent & Income | Total Due; Received; Arrears = max(due sum - received sum, 0); Overdue Items. Panels: 12-month received bars, received by property |
| Leases | Total; Active; Expiring (60 days); Monthly Rent; Deposits Held |
| Units | Total; Occupied; Vacant; Potential Rent |
| Ownership | Records; Clear; Encumbered; Disputed |
| Valuations | Count; Final; Drafts; Total Valued. Panels: value trend, by method |
| Loans | Count; Sanctioned; Outstanding; Monthly EMI. Panel: outstanding by lender |
| Insurance | Policies; Total Coverage; Annual Premium; Expiring (60 days) |
| Dues | Total Dues; Pending; Paid; Overdue |
| Utilities | Accounts; Active; Last Bills Total; Due (60 days) |
| Vendors | Count; Active; Jobs Done |
| Inspections | Count; Scheduled; Needs Follow-up; Completed. Panel: condition |
| Inventory | Items; Total Value; In Use; Damaged |
| Renovations | Projects; In Progress; Budget; Spent |
| Acquisitions | In Pipeline (total minus COMPLETED, DROPPED); Negotiation; Asking Value; Completed |
| Disposals | Count; Expected Value; Sale Proceeds; Sold |
| Due Diligence | Checks; Verified; Pending (PENDING + IN_PROGRESS); Issues Found |
| Contacts | Count; Active. Panel: by role |
| Reminders | Count; Pending; Due (60 days); Overdue; Done |
| Goals | Count; On Track; At Risk; Achieved |
| Activity | Events Logged; Payments; Maintenance; Valuations |

### Overview (`OverviewPage`, `GET overview-data`)

KPI cards, properties table (up to 25) with a selectable property detail panel, portfolio value trend, recent transactions (up to 6), important documents (5), asset goals (up to 4 with progress), and a Quick Actions row of links to other tabs. "View all" links navigate to properties, valuations, rent-income, documents, goals.

### Reports (`ReportsPage`, `GET report-insights`)

KPI cards (property value, annual rental income, expenses, occupancy rate, maintenance costs, asset ROI), value trend, income vs expenses bars (12 months), occupancy donut, a Quick Reports list (links to the tabs valuations, rent-income, expenses, units, maintenance, dues, investments; it does not generate anything), expenses by category, asset performance (ROI, top 6), property-tax summary, and a "Recent Reports" CRUD table over `assetws_reports` with a "Generate Report" button that only creates a record.

### Settings (`SettingsPage`)

KPI cards (category/type/role counts from `setting_group` counts; active reminders = enabled `REMINDER` rows), one panel per setting group listing rows with an enable switch (PATCH `is_enabled` with `version`), and the full CRUD table for `settings-items`.

## 4. Entities

All tables are named `assetws_<key>`, workspace-scoped with the common columns above. Column kinds: str(n) = varchar, text, money = numeric(16,2), pct = numeric(7,2), int, date, bool. Enum columns are varchar(32), NOT NULL, with the first listed value as server default and a pydantic `Literal` check (no DB CHECK constraint). Required fields are NOT NULL in DB and `min_length=1` for strings on create. Each table has one index `(workspace_id, <stats_field>)`. There are no unique constraints.

Validation applied to all resources (schemas.py): str max_length per column; text max 10000; money 0 <= x < 1e14; pct 0 <= x <= 100000; int 0 <= x <= 2,000,000,000; explicit `null` for enum, bool or defaulted int columns is dropped (keeps the default / current value).

| Table | Path | Required | Enum columns (values, first = default) | Other key columns |
|---|---|---|---|---|
| `assetws_properties` | properties | name | property_type RESIDENTIAL COMMERCIAL LAND INDUSTRIAL MIXED_USE; ownership_type SELF JOINT TRUST COMPANY; occupancy_status SELF_OCCUPIED RENTED VACANT UNDER_CONSTRUCTION; status ACTIVE INACTIVE SOLD UNDER_ACQUISITION | address, location, area, area_unit, purchase_date/value, current_value, monthly_rent, annual_expenses, total_units, occupied_units, notes |
| `assetws_physical_assets` | assets | name | category VEHICLE GOLD ELECTRONICS EQUIPMENT FURNITURE VALUABLES OTHER; status ACTIVE INSURED SECURED SERVICE_DUE DISPOSED | asset_code, purchase_date/value, current_value, depreciation_pct, owner_name, location, registration_no, insured (bool), warranty_expiry, next_service_date |
| `assetws_maintenance` | maintenance | title | maintenance_type PREVENTIVE REPAIR SERVICING INSPECTION AMC; priority MEDIUM LOW HIGH; status OPEN IN_PROGRESS SCHEDULED OVERDUE COMPLETED | target_name, category, vendor, due_date, scheduled_time, cost, assigned_to, last_service_date, completed_date, description, checklist |
| `assetws_documents` | documents | title | doc_type SALE_DEED TITLE_DEED EC AGREEMENT TAX_RECEIPT INSURANCE APPROVAL CERTIFICATE OTHER; status ACTIVE EXPIRING_SOON EXPIRED MISSING | linked_to, issued_date, expiry_date, file_url (varchar 500, link text only), verified (bool) |
| `assetws_investments` | investments | name | investment_type PROPERTY LAND REIT FUND OTHER; status ACTIVE EXITED WATCHLIST | invested_value, current_value, ownership_share_pct, expected_return_pct, start_date |
| `assetws_tenants` | tenants | name | tenant_type INDIVIDUAL COMPANY; payment_status PAID DUE OVERDUE UPCOMING NOTICE; status ACTIVE INACTIVE NOTICE VACANT | property_name, unit_no, phone, email, lease_start, lease_end, monthly_rent, deposit, next_due_date, preferred_contact |
| `assetws_expenses` | expenses | title, amount | category PROPERTY_TAX MAINTENANCE INSURANCE REPAIRS UTILITIES ASSOCIATION LEGAL OTHER; status PAID PENDING OVERDUE | property_name, vendor, expense_date |
| `assetws_rent_payments` | rent-payments | tenant_name | status DUE RECEIVED PARTIAL OVERDUE | property_name, unit_no, period_label, due_date, due_amount, received_amount, received_date, payment_mode |
| `assetws_leases` | leases | property_name | status DRAFT ACTIVE EXPIRING EXPIRED TERMINATED | lease_no, unit_no, tenant_name, start_date, end_date, monthly_rent, deposit, escalation_pct, terms |
| `assetws_units` | units | property_name, unit_no | unit_type FLAT FLOOR SHOP OFFICE PLOT OTHER; status OCCUPIED VACANT UNDER_MAINTENANCE | floor, area, area_unit, monthly_rent, tenant_name |
| `assetws_ownership_titles` | ownership-titles | property_name, owner_name | acquisition_mode PURCHASE INHERITANCE GIFT SETTLEMENT ALLOTMENT; status CLEAR ENCUMBERED DISPUTED | ownership_pct, since_date, title_ref, encumbrance |
| `assetws_valuations` | valuations | subject_name, valuation_date, value | subject_type PROPERTY ASSET; method MARKET_VALUE COST INCOME RENTAL_YIELD MANUAL; status FINAL DRAFT | valuer, report_ref (stats field = method) |
| `assetws_loans` | loans | lender | status ACTIVE CLOSED OVERDUE | property_name, loan_no, sanctioned_amount, outstanding_amount, emi_amount, interest_rate, start_date, end_date |
| `assetws_insurance_policies` | insurance-policies | policy_no, insurer | status ACTIVE EXPIRING_SOON EXPIRED CLAIMED CANCELLED | subject_name, cover_type, coverage_amount, premium_amount, start_date, expiry_date, claim_count (int, default 0) |
| `assetws_statutory_dues` | statutory-dues | none | due_type PROPERTY_TAX MUNICIPAL ASSOCIATION WATER_SEWER OTHER; status PENDING PAID OVERDUE | property_name, authority, amount, due_date, paid_date, reference_no |
| `assetws_utilities` | utilities | provider | utility_type ELECTRICITY WATER GAS INTERNET OTHER; status ACTIVE INACTIVE DISCONNECTED | account_no, property_name, last_bill_amount, last_bill_date, due_date, consumption_note |
| `assetws_vendors` | vendors | name | service_type PLUMBER ELECTRICIAN CONTRACTOR FACILITY_MANAGER BROKER VALUER OTHER; status ACTIVE INACTIVE BLACKLISTED | phone, email, rating (pct kind, 0-100000 range), jobs_done (default 0), notes |
| `assetws_inspections` | inspections | title | condition GOOD EXCELLENT FAIR POOR; status SCHEDULED COMPLETED FOLLOW_UP CANCELLED | property_name, inspector, inspection_date, findings, recommendations, followup_date |
| `assetws_inventory_items` | inventory | item_name | category FURNITURE APPLIANCE FIXTURE EQUIPMENT OTHER; status IN_USE STORED DAMAGED DISPOSED | property_name, unit_no, quantity (default 1), item_condition (free text), value, purchase_date |
| `assetws_renovations` | renovations | title | status PLANNED IN_PROGRESS ON_HOLD COMPLETED | property_name, budget, spent, contractor, start_date, end_date, progress_pct (int, default 0) |
| `assetws_acquisitions` | acquisitions | name | status SHORTLISTED NEGOTIATION DUE_DILIGENCE APPROVAL COMPLETED DROPPED | location, property_type (free text), seller, asking_price, offer_price, expected_close |
| `assetws_disposals` | disposals | subject_name | subject_type PROPERTY ASSET; status PLANNED LISTED NEGOTIATION SOLD CANCELLED | buyer, expected_value, sale_value, sale_date |
| `assetws_due_diligence` | due-diligence | subject_name | check_type TITLE EC APPROVALS LITIGATION TAX_DUES POSSESSION OTHER; status PENDING IN_PROGRESS VERIFIED ISSUE | assignee, due_date, remarks |
| `assetws_contacts` | contacts | name | role OWNER TENANT BROKER ADVOCATE BANK BUILDER ASSOCIATION VENDOR OTHER; status ACTIVE INACTIVE | organization, phone, email, address |
| `assetws_reminders` | reminders | title, due_date | reminder_type RENT_DUE LEASE_EXPIRY INSURANCE PROPERTY_TAX MAINTENANCE INSPECTION DOCUMENT_EXPIRY OTHER; priority MEDIUM LOW HIGH; status PENDING DONE SNOOZED DISMISSED | related_to, notify_days_before (default 7) |
| `assetws_goals` | goals | title | goal_type BUY_PROPERTY INCREASE_INCOME REDUCE_DEBT RENOVATION OCCUPANCY OTHER; status ON_TRACK AT_RISK ACHIEVED PAUSED | target_value, current_value, unit_label, target_date |
| `assetws_activities` | activities | title | event_type PURCHASE VALUATION TENANT_CHANGE PAYMENT MAINTENANCE DOCUMENT OWNERSHIP OTHER | description, related_to, occurred_on, amount (no status column; stats field = event_type) |
| `assetws_reports` | reports | name | report_type PROPERTY_VALUE RENTAL_INCOME EXPENSES OCCUPANCY MAINTENANCE TAX PERFORMANCE INVESTMENT; status READY GENERATING FAILED | scope_label, period_label, generated_on, parameters (text) (stats field = report_type) |
| `assetws_settings_items` | settings-items | name | setting_group PROPERTY_CATEGORY ASSET_TYPE VALUATION_METHOD DEPRECIATION UNITS PERMISSION_ROLE NOTIFICATION REMINDER | value, description (500), is_enabled (default true), is_default (default false), sort_order (default 0) (stats field = setting_group) |

Table index fields: indexes are `(workspace_id, status)` except valuations `(workspace_id, method)`, activities `(workspace_id, event_type)`, reports `(workspace_id, report_type)`, settings_items `(workspace_id, setting_group)`.

## 5. API endpoints

All under `/api/v1/assets/workspaces/{workspace_id}`. Tag: "Assets & Property screens".

Permissions: reads use `asset.screen.read`; every write uses `asset.screen.manage`. All 29 resources share this single pair (namespace `asset`, resource `screen`). `register_permissions` registers it with the default role grants of the migration helper (workspace admin/manager and organization admin get all, member roles get read). The finer per-action keys (create, update, delete) are not used by these routes.

Per resource `{path}` (CRUD kit):

| Method | Path | Notes |
|---|---|---|
| GET | `/{path}` | `q` searches the spec `search` fields; `sort` over created/updated plus date, money, str and int columns; filters on every enum column plus `location` (properties, assets), `vendor` (maintenance), `property_name` (tenants, units), `unit_no` (tenants); `limit`, `offset`, `include_deleted`; response `{items,total,limit,offset}` |
| POST | `/{path}` | 201 |
| GET | `/{path}/stats?group_by=` | counts per value of the stats field (default `status`) |
| GET | `/{path}/{id}` | |
| PATCH | `/{path}/{id}` | optional `version`; mismatch gives 409 VERSION_CONFLICT |
| DELETE | `/{path}/{id}` | soft delete, 204 |
| POST | `/{path}/{id}/restore` | |

Aggregate endpoints (read permission, same transaction/authorize pattern):

| Method | Path | Behaviour |
|---|---|---|
| GET | `/overview-data` | Overview payload (see section 6) |
| GET | `/report-insights` | Reports payload (see section 6) |
| GET | `/value-trend?subject_type=PROPERTY|ASSET&months=2..60` (default PROPERTY, 12) | monthly portfolio value points |
| GET | `/summary/{path}` | `{total, sums{money field: sum}, counts{enum field:{value:n}}, upcoming_60d{date field:n}, overdue, due_field}`; unknown path gives 404 UNKNOWN_RESOURCE |
| GET | `/grouped/{path}?group_by=&sum_field=&limit=1..50` | top groups by sum (or count); `group_by` must be a str or enum column, `sum_field` a money, pct or int column, else 422 INVALID_FIELD |
| GET | `/series/{path}?date_field=&sum_field=&months=1..36` | per-month sum and count over a date column; date_field must be a date column, else 422 INVALID_FIELD |

Route ordering note: aggregate routes (`overview-data`, `report-insights`, `value-trend`, `summary/...`, `grouped/...`, `series/...`) are registered before the CRUD routers.

## 6. Business rules

There are no state-machine guards: `status` and every enum are free to move to any allowed value via PATCH. The only enforced rules are field validation (section 4), optimistic locking, workspace type guard and permission checks. Derived fields are never written server-side (no auto status change when a due date passes; for example a maintenance row does not become OVERDUE by itself).

Aggregate rules (`aggregates.py`, constant `SOON_DAYS = 60`):

- `summary`: `total` of live rows; `sums` of every money field; enum-value counts per enum field; `upcoming_60d[date field]` = rows with that date between today and today+60, excluding the resource's "closed" statuses; `overdue` = rows with the resource `due_field` before today and status not in "closed".
- Closed statuses and due fields (used for upcoming and overdue):

| Resource | due_field | closed statuses |
|---|---|---|
| properties | none | SOLD |
| physical_assets | next_service_date | DISPOSED |
| maintenance | due_date | COMPLETED |
| documents | expiry_date | MISSING |
| investments | none | EXITED |
| tenants | lease_end | INACTIVE, VACANT |
| expenses | expense_date | PAID |
| rent_payments | due_date | RECEIVED |
| leases | end_date | EXPIRED, TERMINATED |
| loans | end_date | CLOSED |
| insurance_policies | expiry_date | EXPIRED, CANCELLED |
| statutory_dues | due_date | PAID |
| utilities | due_date | INACTIVE, DISCONNECTED |
| inspections | inspection_date | COMPLETED, CANCELLED |
| renovations | end_date | COMPLETED |
| acquisitions | expected_close | COMPLETED, DROPPED |
| disposals | none | SOLD, CANCELLED |
| due_diligence | due_date | VERIFIED |
| reminders | due_date | DONE, DISMISSED |
| goals | target_date | ACHIEVED, PAUSED |

  Resources without a `closed` list do not filter on status for upcoming (units, ownership_titles, valuations, vendors, inventory_items, contacts, activities, reports, settings_items).
- `value_trend`: takes valuations with the given `subject_type` and `status = FINAL`, ordered by date; for each of the last N months carries forward the latest value of every subject and sums them. `current` = last point, `change_pct` = (current - first) / first * 100 rounded to 1 decimal, null when the first point is 0.
- `overview.kpis`: `total_properties` = number of live properties (limited to 200 read); `total_asset_value` = sum of `current_value` of properties not SOLD, falling back to the value-trend current when that sum is 0; `monthly_rental_income` = sum of `monthly_rent` of ACTIVE properties; `maintenance_pending` = maintenance rows not COMPLETED; `documents_expiring_soon` = documents with expiry in the next 60 days; `portfolio_occupancy_pct` = sum(occupied_units) / sum(total_units) * 100 when total_units > 0, otherwise share of ACTIVE properties whose occupancy_status is RENTED or SELF_OCCUPIED.
- `overview.properties` rows add `occupancy_pct` (occupied/total units, rounded, null without units) and `maintenance_pending` matched by `maintenance.target_name == property.name` (text match).
- `overview.recent_transactions`: latest 5 received rent rows (INCOME, positive amount, title "Rent Received - <tenant>") plus latest 5 expenses (EXPENSE, negative amount), merged, sorted by date, first 6 returned.
- `overview.goals` progress = min(100, round(current_value / target_value * 100)), 0 without target.
- `insights.kpis` (trailing 12 months for flows): `total_property_value` = sum current_value of non-SOLD properties; `purchase_value` likewise; `annual_rental_income` = sum of `received_amount` with `received_date` in the window; `total_expenses` = sum of expenses dated in the window; `maintenance_costs` = sum of maintenance `cost` with `due_date` in the window; `occupancy_rate_pct` = OCCUPIED units / all units (units table; falls back to property unit counts when no units exist); `asset_roi_pct` = (rental income - expenses) / total value * 100.
- `insights.asset_performance`: per non-SOLD property with a value, ROI = (monthly_rent * 12 - annual_expenses) / current_value * 100, top 6 descending.
- `insights.tax_summary`: sums of `statutory_dues` with `due_type = PROPERTY_TAX`: paid = PAID; pending = PENDING + OVERDUE; total = all.
- `insights.expenses_by_category`, `income_vs_expenses` (12 monthly points), `occupancy {occupied, vacant}`, `value_trend` as described.

## 7. Known gaps and partial areas (verified)

- No Nominees & Beneficiaries screen (16.25 has no mock and no resource).
- No Transactions tab or table; the Overview "Recent Transactions" panel is derived from rent payments and expenses only.
- Records are not linked: no foreign keys between properties, units, tenants, leases, rent payments, loans, insurance, documents, etc. Links are free-text names, so renaming a property does not update related rows and aggregates keyed on names (maintenance pending per property) break on mismatch.
- No file upload or storage integration for documents: `file_url` is a text field (max 500 chars) shown as "File link".
- Reports: "Generate Report" and Quick Reports do not produce a report file or run a query; the Reports table stores report-run records entered by the user and the Quick Reports list only links to other tabs. No export or scheduling.
- Settings items are stored and toggled but are not consumed by any other screen or by the backend (they do not change enums, valuation method, depreciation, units or notification behaviour). `PERMISSION_ROLE` items do not change RBAC.
- Reminders are plain records. No scheduler creates reminders from lease, insurance, document or tax dates, and no notification or event is emitted by this package (no event publishing code in `assets_screens`).
- No automatic status derivation: statuses such as OVERDUE, EXPIRING_SOON, EXPIRED, SERVICE_DUE are user-entered; only the KPI counters for "overdue" and "due in 60 days" are computed from dates.
- Depreciation is a stored percentage (`depreciation_pct`); nothing calculates it. `insured` on assets is a manual flag unrelated to insurance policies.
- Ownership percentages are not validated to sum to 100 per property and there is no ownership history.
- Valuations do not update `current_value` on properties or assets; the value trend uses valuation rows only.
- Currency is not stored; amounts are unit-less numerics (the UI formats them with its own money formatter).
- Finer permissions: only `asset.screen.read` and `asset.screen.manage` exist for these screens; there is no per-resource or approve/export permission.
- Legacy tabs `vehicles`, `equipment`, `valuables` remain and are not backed by the new tables.
- Cross-workspace links (Finance, Legal, Family) are not implemented.

## 8. Deviations from earlier specs

| Spec file | Earlier spec | Software does instead |
|---|---|---|
| `spec/12-assets-property/19-assets-property-permissions.md` | per-area keys: `asset.read/create/update/archive`, `property.*`, `vehicle.*`, `valuation.*`, `maintenance.*`, `asset_insurance.*` | a single pair `asset.screen.read` and `asset.screen.manage` for every Assets & Property screen resource (the legacy module keeps its own keys) |
| `spec/12-assets-property/02-properties.md`, `03-vehicles.md`, `04-equipment-appliances.md`, `05-valuables.md` | separate property, vehicle, equipment, valuable entities with detail tables | properties in `assetws_properties`; vehicles, gold, electronics, equipment, furniture and valuables are one table `assetws_physical_assets` with a `category` enum; no vehicle- or equipment-specific detail tables in the new screens (legacy `asset_vehicle_details`, `asset_equipment_details`, `asset_valuable_details` remain unused by the new UI) |
| `spec/12-assets-property/07-acquisition-and-disposal.md` | acquisition and disposal describe how an asset entered or left the portfolio (acquisition_type, finance_transaction_id, document links, currency) | `acquisitions` is a purchase pipeline (stages SHORTLISTED to COMPLETED/DROPPED, asking/offer price) and `disposals` is a sale tracker (PLANNED to SOLD/CANCELLED); no acquisition_type enum, no finance transaction or document links, no currency |
| `spec/12-assets-property/06-ownership-and-coownership.md` | ownership updates should preserve history, percentages validated | one editable row per owner per property, no history, no total-percentage validation |
| `spec/12-assets-property/22-assets-property-api-requirements.md` | API areas under legacy resource names, explicit currency, structured errors for invalid ownership percentage, invalid valuation date, invalid currency, inaccessible linked record, archived asset mutation, conflicting disposal status | generic CRUD under `/assets/workspaces/{id}/<path>`; only schema validation (422), version conflict (409) and invalid-field errors exist; none of the domain-specific errors above are raised; no currency |
| `spec/12-assets-property/12-loans-and-liens-references.md`, `13-tenancy-and-lease-references.md`, `14-utilities-and-services.md`, `16-warranties.md`, `11-taxes-and-charges.md` | reference records linked to assets | standalone tables (`loans`, `leases`/`tenants`/`units`/`rent-payments`, `utilities`, `statutory-dues`); warranties exist only as `warranty_expiry` on a physical asset (no warranty table) |
| `spec/12-assets-property/17-reminders-and-renewals.md` | reminders and renewals | manual reminder records; no generated renewals |
| `spec/12-assets-property/18-asset-timeline-and-activity.md` | timeline of asset events | `activities` is a manually logged table; no automatic events from other screens |
| `spec/12-assets-property/21-assets-property-events.md` | domain events | none emitted by `assets_screens` |
| `spec/12-assets-property/24-assets-property-reports.md`, `25-assets-property-settings.md` | reports and settings | a Reports page with computed KPIs and charts plus stored report records; settings as grouped toggle records with no behavioural effect |
| `spec/12-assets-property/01-assets-property-overview.md` | legacy summary cards | Overview built from `overview-data` over the new tables |
