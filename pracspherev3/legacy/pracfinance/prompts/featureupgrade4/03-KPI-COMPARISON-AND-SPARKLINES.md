# Part 03 - KPI tiles over a range: flows, balances, comparison, sparklines (request A3 frontend, A4, A5, A6)

## 3.1 Range KPIs + comparison maths (one commit)
- Pure `comparison.ts` in finance-home (tests): `previousRange(range, preset, mode, today)`:
  - mode `previous` (default): FY -> previous FY; quarter -> previous quarter; month -> previous month; FY to date / month-to-date / quarter-to-date -> the same number of days from the start of the previous FY / month / quarter ("MTD vs 1–22 Sep"; clip day 31 -> 30/28/29 for shorter months); last 12 months -> the 12 months before; custom N days -> the N days immediately before.
  - mode `last_year`: same dates one year earlier (29 Feb -> 28 Feb).
  - `comparisonLabel` -> "vs FY 2024-25", "vs Q1 FY 2026-27", "MTD vs 1–22 Sep 2026", "vs 01 Apr – 22 Oct 2025".
- Tiles: Revenue / Expenses / Net profit are flows over the effective range; Cash / Receivables / Payables / Equity are balances as of the effective `to` (use `receivables_as_of` / `payables_as_of` from Part 02; fall back to `receivables`/`payables` only when the field is absent and mark the tile "as of today"). Previous values call `/pulse/dashboard` with the previous range, so previous balances use the previous range's end.
- Toggle "vs previous period" / "vs same period last year" next to the At a glance heading; kept in the URL as `cmp=prev|yoy` (default omitted).
- Heading: "Period: FY 2025-26 (01 Apr 2025 – 31 Mar 2026)"; month-to-date shows the effective dates.

## 3.2 Empty and colour rules (one commit)
In `kpiDelta.ts` / `rules.ts` (tests):
- Current range has no postings (all flows 0 and the series has no movement) -> tile value area shows "No postings yet this period" in neutral grey, no delta.
- Previous value missing / 0 / the previous call failed -> "No comparison data" (neutral). **Never** "down 100%" because the current range is empty.
- Delta text "▲ 12.4% vs FY 2024-25" (arrow + % + label, not colour only), good/bad per FU3's per-metric direction rules.
- Tile top-border colour follows exactly the same good/bad/neutral result as the delta; neutral when there is no delta, value is ₹0, or a "good when up" metric is negative (no green bar on a ₹0 / negative tile).

## 3.3 Sparklines from the series endpoint (one commit)
- Replace FU3's "one call per period, last 6 periods" with **one** `GET /pulse/dashboard/series?granularity=auto` call for the effective range. Daily <= 31 days, weekly <= 6 months, monthly beyond (FY = 12 points). The last point must equal the tile value (same as-of logic) - add a test with fixtures.
- Cache per entity + range for the page session; Refresh clears it. A failed series call hides only the sparkline. `aria-label` describes granularity and trend.
- If the endpoint is absent (older API: 404), fall back to no sparkline - not to the old N-call loop.

## 3.4 Live sections stay live (one commit, may be tiny)
- Needs attention / work queue and Recent activity are **not** filtered by the range and keep "Live · as of <generated_at>". Add a one-line note under At a glance when the range is not the current month: "Work queue and activity below are live, not for this range."
- Test that changing the range does not refetch `/finance-home/summary`.

Screenshots (1440): default (MTD), Last FY (with YoY toggle on), custom range, an empty period, a tile with no comparison data.
