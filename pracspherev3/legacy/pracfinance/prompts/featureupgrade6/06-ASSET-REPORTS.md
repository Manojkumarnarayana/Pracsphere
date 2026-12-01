# Part 06 - Asset reports, CARO physical verification, tags/QR (request Phase 2 Reports)

All reports are read-only, scoped by entity + date range (FY default), with on-screen tables and `.xlsx` export via openpyxl (reuse the writer style of `financials/export.py`).

## 6.1 Fixed asset register - Schedule III format (one commit)
- GET `/assets/reports/register?legal_entity_id&from&to`. Per class it returns:
  - Gross block: opening, additions, disposals/adjustments, revaluation, closing.
  - Depreciation/amortisation: opening, for the period, on disposals, impairment, closing.
  - Net block: closing, opening.
- Tangible and intangible classes are separate (Schedule III Note on PPE / Intangibles). CWIP is shown separately with its ageing (< 1 y, 1-2 y, 2-3 y, > 3 y, as Schedule III requires).
- Opening uses the opening-import figures where present.

## 6.2 Depreciation schedules, additions/disposals (one commit)
- Book schedule per asset for the range (from posted runs, not recomputed).
- Tax schedule per block per FY from Part 03's tax engine (opening WDV, additions >= 180 / < 180 days, deletions, depreciation full/half, additional depreciation, closing WDV), laid out to feed Form 3CD clause 18.
- Additions report (source link, put-to-use date, ITC capital-goods flag) and disposals report (proceeds, NBV, gain/loss).

## 6.3 CARO physical verification register (one commit)
- Migration: `asset_verifications(id, asset_id, verified_on, verified_by, location_found, condition, discrepancy, note)`.
- POST `/assets/{id}/verifications`; register report GET `/assets/reports/verification?as_of` shows every asset with its last verification, overdue flag (older than the entity's cycle, default 365 days - a named constant) and discrepancies (CARO 2020 clause 3(i)(b)).
- UI: a "Verify" action on the asset card and a register view with filters.

## 6.4 Asset tags + QR labels (one commit)
- Add `qrcode@1.5.4` to `apps/assets` only.
- Labels page: select assets -> printable sheet (CSS print layout, A4, 3x8), each label with tag, name, class and a QR encoding the asset's URL in PracAssets (path + asset id only, no personal data).
- Screenshots: `06-register-1440.png`, `06-labels-1440.png`.

## Report
Per 00-CONTEXT.
