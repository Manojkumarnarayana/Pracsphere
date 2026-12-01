# FU7 - Asset tracking in PracAssets (AssetTiger parity, built for India)

Asked by Sai on 2026-11-16: enter test data in AssetTiger (assettiger.com, his company "SV AND ASSOC..."), test it, and bring it into
PracAssets, built for India. (The first site opened, AssetAccountant, is a UK/AU depreciation register; Sai switched to AssetTiger.)

PracAssets already had the books side (Schedule II classes, SLM by days / WDV, the income-tax block book, CWIP, Schedule III and Form 3CD
reports, CARO physical verification, QR labels). AssetTiger is an asset *tracking* product: who has an asset, where it is, its state,
maintenance, warranties, contracts, insurance. FU7 adds that layer. Tracking never posts to the ledger.

## What was built

| AssetTiger | PracAssets (FU7) |
|---|---|
| Sites, Locations, Departments, Persons/Employees, Customers, Categories + Sub-categories | Masters per company (`asset_sites` ... `asset_sub_categories`); sites and customers carry the GST state code, a 6-digit PIN code and a GSTIN checked with its checksum and against the state; persons have an employee ID (unique), site, location, department |
| Asset form: description, tag, purchase date, cost, purchased from, brand, model, serial, site/location/category/department, funding | The register asset plus `brand`, `model`, `serial_no`, `purchased_from`, site / location / department / sub-category, linked parent, fund and funded amount, and the GST credit taken on purchase (`PATCH /assets/{id}/tracking-info`) |
| Events: Check out / Check in, Lease / Lease return, Lost / Found, Repair, Broken, Move, Dispose, Donate, Sell, Reserve, custom events | `POST /assets/{id}/track` (+ `asset_ids` for several assets; 'transact as a whole' children follow their parent; all or nothing), `POST /assets/{id}/reservations`; custom events with their own fields (`asset_custom_events`). A pure state machine (`tracking_rules.TRANSITIONS`) says which event is possible from which status, with the reason when not |
| Setup > Events (switch events off) | `asset_tracking_settings.events_json`; switching a group off takes its pair (lease + lease return) |
| Maintenance (title, details, due, by, status, completed, cost, repeating every n days / weeks / months / years) | `asset_maintenances`; completing a repeating one schedules the next from its due date (month ends clamped); vendor GSTIN; link to an AMC / CMC contract |
| Warranties (length, expiry, notes) | `asset_warranties`; expiry = start + months - 1 day |
| Contracts / Licenses | `asset_contracts` with Indian kinds: AMC, CMC, software licence (seats enforced), lease taken, rental, other |
| Insurance | `asset_insurances`; flags a policy whose sum insured is below the cost of the assets it covers (under-insured) |
| Funding | `asset_funds` (budget) and per-asset funded amount (cannot exceed cost) |
| Linking (parent / child, transact as a whole) | `assets.parent_asset_id`, `transact_as_whole`; cycles refused |
| Dashboard (active assets, value, NAV, purchases in fiscal year, value by category, feeds) | `GET /assets/tracking/dashboard`: Indian FY (April-March), cost of assets in use, net book value from posted runs, cost by class, counts by status, latest check-outs / check-ins / repairs |
| Alerts (assets past due, leases, maintenance due / overdue, warranties, contracts, insurance) | `GET /assets/tracking/alerts` + reservations starting and **tracking vs books** (sold/donated/disposed in tracking but still in the books, or the reverse); windows per company |
| Reports (by person, by status, transactions, maintenance, ...) | `GET /assets/tracking/reports/{assets,transactions,by-person,maintenance,warranties,contracts,insurance,reservations}` with server filters and `format=xlsx` |
| Import (sites, locations, departments, persons, customers) | `POST /assets/tracking/import/{kind}/{preview,commit}` - CSV or XLSX, every row checked (state, PIN, GSTIN, email, the site / location / department named), commit all or nothing |

### India-specific additions (not in AssetTiger)

- **GST on selling used capital goods** (CGST Act s.18(6), CGST Rules r.40(2)): when the asset's purchase credit is recorded, a Sell event
  stores the higher of the credit less 5 percentage points per quarter or part from the invoice date, and the tax on the sale value
  (`detail_json.gst`). Guidance only, never posted.
- **Credit reversal on loss, donation, write-off** (s.17(5)(h)): the suggested reversal by the same remaining-credit method.
- **Books link**: Sell / Donate / Dispose in tracking set `books_disposal_pending`; the Dispose action (journal, gain / loss) stays in the
  register; the alert lists the asset until both agree.
- Indian FY dashboard, GST state codes, PIN codes, GSTINs, ₹ / Indian digit grouping, AMC / CMC contract kinds, premium incl. GST.

## Test data (entered in AssetTiger on 16-11-2026 and loaded into PracAssets by `tests/test_fu7_tracking_api.py`)

| Tag | Asset | Class | Cost (₹) | Purchased | Life | Salvage (₹) | Method in AssetTiger |
|---|---|---|---|---|---|---|---|
| AT-T001 | Dell Latitude 5450 Laptop | Computers | 85,000 | 10-04-2026 | 36 m | 4,250 | Straight line |
| AT-T002 | Office Workstation Desks (set of 6) | Furniture | 2,40,000 | 15-05-2026 | 120 m | 12,000 | Straight line |
| AT-T003 | CNC Lathe Machine | Plant and machinery | 12,50,000 | 01-06-2026 | 180 m | 62,500 | Declining balance |
| AT-T004 | Hyundai Creta Company Car | Vehicles | 14,50,000 | 20-07-2026 | 96 m | 72,500 | Straight line |
| AT-T005 | Tally Prime Gold Licence | Software | 54,000 | 01-04-2026 | 36 m | 0 | Straight line |
| AT-T006 | Daikin Split AC 1.5T | Equipment | 65,000 | 15-01-2026 | 60 m | 3,250 | Straight line |

Masters: site YRDY (Hyderabad, Telangana 500081), location HERE, departments Accounts and IT, persons Ravi Teja (EMP-T01, Accounts) and
Priya Sharma (EMP-T02, IT), customer Kiran Rao / Test Lessee Pvt Ltd. Events: laptop checked out to Priya 16-11-2026 due 30-11-2026; car
leased to Kiran 01-11-2026 to 20-11-2026; desks broken 10-11 and sent for repair 12-11 (₹3,500); AC sold 30-09-2026 for ₹40,000; CNC
quarterly maintenance due 20-11-2026.

### Results side by side

| Check | AssetTiger | PracAssets |
|---|---|---|
| Active assets / value / purchases in FY | 5 / ₹30,79,000 / ₹30,79,000 (5 assets) | 5 / ₹30,79,000.00 / ₹30,79,000.00 (5) - same |
| Laptop depreciation FY 2026-27 | ₹26,916.67 (12 full months from April) | ₹26,229.01 (from 10-04-2026, by days) |
| Desks FY 2026-27 | ₹20,900.00 (11 full months from May) | ₹20,035.04 (from 15-05-2026) |
| Car FY 2026-27 | ₹1,29,140.62 (9 full months from July) | ₹1,20,213.04 (from 20-07-2026) |
| Tally licence FY 2026-27 | ₹18,000.00 | ₹17,983.58 (by days: the 36-month life is 1,096 days, 29-02-2028 included) |
| CNC lathe FY 2026-27 | ₹69,444.44 ("declining balance" = 1/15 = 6.67% a year) | ₹1,76,189.77 (Schedule II WDV rate 1 - 0.05^(1/15) = 18.10%) |
| Net book value of assets in use at 30-11-2026 | NAV ₹29,22,344 | ₹28,64,757.77 (posted run to 30-11-2026) |
| AC sale 30-09-2026 for ₹40,000 | recorded as Sold | Sold, plus GST guidance: credit ₹9,915.25 less 15% (3 quarters) = ₹8,427.96 > tax on value ₹7,200 -> ₹8,427.96 payable; books disposal flagged |

The depreciation differences are deliberate: Schedule II asks for depreciation pro rata from the date an asset is added, and for WDV the
rate that brings cost to the residual value over the useful life. AssetTiger charges whole months from the purchase month and its declining
balance uses 1/life. PracAssets keeps its Companies Act engine (FU6-03).

## Not built (GAP-AST-18..22 in spec/11)

Photos and documents per asset (PracVault / PracOffice hold files); email on check-out and reminder emails; Replicate (duplicate an asset);
funds expiry alerts; custom fields on the asset form; AssetTiger's mobile app scan flow (GAP-AST-14 already covers the phone scan).

## Files

`migrations/195_assets_tracking.sql`; `modules/assets/{tracking_rules,tracking,tracking_schemas}.py`, models in `modules/assets/models.py`;
`api/assets_tracking.py` (registered before `api/assets.py`); `core/authorization_enforcement.py` (`tracking` collection, object scope);
tests `tests/test_fu7_tracking_rules.py` (UT-FU7-01..06), `tests/test_fu7_tracking_api.py` (TT-FU7-10..13, PostgreSQL);
frontend `apps/assets/src/app/tracking.ts`, `src/features/tracking/*`, `src/components/{GridTable.tsx,grid.ts,xlsx.ts}`.
