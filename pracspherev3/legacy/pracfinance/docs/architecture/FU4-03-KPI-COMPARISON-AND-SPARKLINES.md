# Feature Upgrade 4, Part 03: KPI tiles over a range (comparison, empty and colour rules, sparklines, live sections)

Date: 2026-10-22. Spec: APP-01 (HOME-3). Prompt: `prompts/featureupgrade4/00-CONTEXT.md` + `03-KPI-COMPARISON-AND-SPARKLINES.md` (request A3 frontend, A4, A5, A6). Frontend only (`apps/finance-home`): no backend change, no migration, `packages/ui` not touched.

## Why
Part 01 let Finance Home show any range and Part 02 gave the API as-of receivables / payables and a series endpoint. The tiles still compared with "the period before" through FU3's one-call-per-period loop: nothing for FY to date or a custom range, today's receivables for a past FY, "new" or "down 100%" for an empty range, and a green bar on a ₹0 tile.

## What was built
### 3.1 Range KPIs and comparison maths
- `src/app/comparison.ts` (pure; imports only `@pracfinance/ui` range helpers, so Part 04 can move it to `packages/ui`): `comparison(range, preset, mode, today)` -> `{current, previous, label, shape, toDate}`, plus `previousRange`, `comparisonLabel`, `rangeShape`, `formatDates`, `comparisonFromQuery` / `withComparisonQuery`.
  - Shape: `fy` (this / last FY, `fy:`, FY to date, or a range that is exactly an FY), `quarter`, `month` (a range that is exactly a calendar month), `last_12_months`, else `days`.
  - Mode `previous`: a whole FY / quarter / month -> the one before ("vs FY 2024-25", "vs Q1 FY 2026-27", "vs Sep 2026"); a partial one (running month / quarter / FY, FY to date) -> the same number of days from the previous unit's start, cut at that unit's end ("MTD vs 1–22 Sep 2026", "QTD vs 01 Jul – 22 Jul 2026", "vs 01 Apr – 22 Oct 2025"; MTD on 31 Oct -> 1–30 Sep); last 12 months -> the 12 months before; N days -> the N days immediately before ("vs 16 Aug – 14 Sep 2026").
  - Mode `last_year`: the same dates a year earlier; 29 Feb -> 28 Feb; whole months stay whole (Feb 2029 -> 1–29 Feb 2028).
- Toggle "vs previous period" / "vs same period last year" (`role="group"`, `aria-pressed`) next to the At a glance heading; kept in the URL as `cmp=yoy` (the default is not written; other keys and the hash are kept, and `withRangeQuery` keeps `cmp`).
- Tiles: Revenue / Net profit are flows over the effective range; Cash / Receivables / Payables / Equity are balances as of its end, the foot note adds "· as of DD MMM YYYY" (`as_of_date`). The previous figure is one `/pulse/dashboard` call for the compared range, so previous balances are as of the compared range's end.
- **Receivables / Payables (`kpiDelta.ts` `kpiFigure`, lead rule GAP-HOME-17)**: use `receivables_as_of` / `payables_as_of`. If that is 0 or absent and the old `receivables` / `payables` (today's open balance due) is not 0, the tile shows the old value labelled **"Open balance today"** with an info mark whose tooltip (and screen-reader text) names the limitation: party-ledger companies (NIVAH, the Tally clone) have no billing control account, so the as-of figure is 0 (GAP-HOME-17); an older API without the field gets its own sentence. Such a tile has no delta and no sparkline. `kpiPreviousValue` compares as-of with as-of only.
- Heading unchanged from Part 01 ("Period: FY 2025-26 (01 Apr 2025 – 31 Mar 2026)"; running ranges show the effective dates).

### 3.2 Empty and colour rules (`kpiDelta.ts`, `rules.ts`)
- `kpiDelta` returns `{kind: 'change', text, display, ...}` or `{kind: 'none', text: 'No comparison data'}`; it never returns "new" or a percentage off a missing / 0 / failed previous. `display` = arrow + % + the comparison label ("▲ 12.4% vs FY 2024-25", "■ no change MTD vs 1–21 Sep 2026"); `text` is the spoken form ("up 12.4% vs FY 2024-25"), in a visually hidden span and the tile link's accessible name.
- `noPostings(dashboard, series)`: revenue, expenses and net profit all 0 and, when the series is known, no bucket flow and no balance change between buckets. Then the flow tiles show "No postings yet this period" in neutral grey in the value area, with no delta and no sparkline.
- `tileTone(metric, value, delta)`: the top border is the delta's tone (success -> good, critical -> danger, warning -> warning); neutral with no delta or "No comparison data", at ₹0, and for a negative "higher is better" metric. FU3's sign-based Net profit border is gone.

### 3.3 Sparklines from the series endpoint (`series.ts`, `api.ts dashboardSeries`)
- One `GET /pulse/dashboard/series?legal_entity_id&from_date&to_date&granularity=auto` per effective range (server: daily <= 31 days, weekly <= 183, monthly beyond; FY = 12 points). `seriesSpark`: flows as the **running total** across buckets, balances at each bucket end, so the last point equals the tile (tested with fixtures).
- Cache: `<entity>:<from>:<to>` maps for the series and the compared dashboard, for the page session; Refresh clears both. A failed call hides only the sparkline (series) or shows "No comparison data" (compared dashboard); a 404 (older API) gives no sparkline - FU3's per-period loop is removed (`periods.ts kpiHistoryRanges` and `rules.ts KPI_SPARKLINE_PERIODS` deleted).
- `aria-label` (`seriesTrendLabel`): "Revenue, daily running total, 01 Oct 2026 to 21 Oct 2026: rising, from ₹1,36,000 to ₹28,56,000"; balances read "... monthly balance ...". Bucket words: "21 Oct 2026", "week of 05 Oct 2026", "Oct 2026".

### 3.4 Live sections stay live
- Needs attention / work queue and Recent activity are not filtered by the range and keep "Live · as of <generated_at>". `periods.ts liveSectionsNote(range, today)` adds "Work queue and activity below are live, not for this range." under At a glance unless the range is the whole current calendar month.
- The summary effect does not depend on the range; the harness checks that a range change makes no `/finance-home/summary` call.

## Decisions
The user delegated small choices; these were taken:
1. **Six tiles stay** (Revenue, Net profit, Cash, Receivables, Payables, Equity - spec HOME-3 and FU3's 12-column grid). The prompt's "Revenue / Expenses / Net profit are flows" is read as the flow rule; expenses still feed the empty check and the net-profit hint. An Expenses tile was not added.
2. **"No postings yet this period" applies to the flow tiles only.** Balance tiles keep their as-of balance (a true figure carried in from earlier) and compare normally.
3. **Flow sparklines are cumulative** (running total over the range): the prompt requires the last point to equal the tile value, which per-bucket flows cannot do.
4. **"Partial" = not the whole unit**, not only `effectiveRange`'s `toDate`: FY to date ends on today, so `effectiveRange` does not mark it as running, but it is compared like a running FY.
5. **"Same number of days"** is counted literally for partial FYs / quarters (an FY to date over 29 Feb compares with one more calendar day of the year before), cut at the previous unit's end; for months this equals "the same day numbers" ("MTD vs 1–22 Sep").
6. **Labels**: whole units by name; partial month "MTD vs 1–22 Sep 2026" (day numbers, as in the prompt); partial quarter "QTD vs 01 Jul – 22 Jul 2026"; FY to date and everything else "vs <dates>" (the prompt's "vs 01 Apr – 22 Oct 2025").
7. **The previous call's loading state shows no delta** (not "No comparison data"); only an answered-and-empty or failed call says "No comparison data".
8. **Border overrides**: a negative good-when-up tile is neutral even when its delta is red or green; the delta text keeps its own colour and arrow.
9. **Party-ledger fallback is decided per tile** (receivables and payables separately) and the tooltip is a `title` plus visually hidden text (keyboard and screen-reader users get the sentence through the tile's text).
10. **`noPostings` cannot see movement inside the first series bucket** (the series gives balances at bucket ends): a balance-only journal on day 1 of a daily series with no flows reads as "no postings". Accepted: flows are what the flow tiles show.
11. **The live note** shows for any range except the whole current calendar month (a custom 1–22 Oct also shows it).

## Tests
- `pnpm --filter @pracfinance/finance-home test`: **17 files, 172 tests passed** (was 15 files / 143 tests before Part 03: +15 `comparison.test.ts`, +6 `series.test.ts`, +5 `kpiFigure`, +1 `kpiDelta` MTD label, +3 `noPostings`, +2 `tileTone`, +1 `liveSectionsNote`, -4 `kpiHistoryRanges`).
- `pnpm --filter @pracfinance/finance-home build` (`tsc -b && vite build`): passed. `packages/ui` unchanged, so its tests and the all-apps build were not needed.
- No linter exists in the repository (GAP-HOME-15); none was run.
- Mocked harness `apps/finance-home/tests/screens.mock.cjs`, new part `fu4-03` (Vite on 127.0.0.1:5470, fixed clock 21 Oct 2026 10:30 IST). The mock now spreads each month's flows over its days in whole paise and reads balances per month, so any range's dashboard equals the sum of its series buckets; it serves `/pulse/dashboard/series` (auto buckets, clipped edges), `receivables_as_of` / `payables_as_of` / `as_of_date`, an empty month (Aug 2025), a failing compared range and a party-ledger company. **43 of 43 checks in each auth mode** (signed in and header): every MTD delta reads arrow + % + "MTD vs 1–21 Sep 2026"; only the current and the compared dashboard calls (no per-period loop); one series call with `granularity=auto`; sparkline labels end at the tile value (daily revenue running total, daily cash balance, weekly custom range, monthly FY); as-of note; borders follow deltas; range change does not refetch the summary; live note and "Live · as of" kept; cached range not refetched, Refresh refetches; YoY: `cmp=yoy` in the URL, "vs FY 2024-25", survives a reload, removed when switched back; empty period; "No comparison data" on every tile with neutral borders; party-ledger fallback (label, GAP-HOME-17 tooltip, no delta / sparkline); series 404 -> no sparklines, deltas kept, 2 dashboard calls. **axe-core (WCAG 2.0 / 2.1 A + AA): 0 violations** on the default view with the toggle and on the party-ledger view.
- Part 01's `fu4-01` harness re-run against the new mock (screenshots to a scratch folder): 54 / 54 checks.
- Run: `cd apps/finance-home; node_modules/.bin/vite --port 5470 --strictPort --host 127.0.0.1`, then `node tests/screens.mock.cjs http://127.0.0.1:5470 fu4-03 after [header]`. Vite was stopped afterwards; port 5470 is free.

Screenshots in `docs/architecture/fu4-screens/` (1440 px, signed in):
- `03-default-1440.png` - Oct 2026 month to date, "MTD vs 1–21 Sep 2026" deltas, daily sparklines, the toggle.
- `03-last-fy-yoy-1440.png` - FY 2025-26 with "vs same period last year": "vs FY 2024-25", monthly sparklines, the live note.
- `03-custom-range-1440.png` - 01 Jul – 14 Oct 2026: "vs 17 Mar – 30 Jun 2026", weekly sparklines.
- `03-empty-period-1440.png` - Aug 2025 with no postings: "No postings yet this period" on Revenue / Net profit.
- `03-no-comparison-1440.png` - the compared range's call fails: "No comparison data" on every tile, neutral borders.
- `03-party-ledger-1440.png` - extra: Receivables / Payables "Open balance today" (GAP-HOME-17).

## Proposed gaps
None new. GAP-HOME-03 is closed (series endpoint used). GAP-HOME-17 stays open; Finance Home's fallback is recorded on it.

## Manual check
Not run against the dev API: this part is frontend only and the dev API (8050) / Docker stack were not touched or restarted (00-CONTEXT). The live page needs Part 02's API (series endpoint, as-of fields) to draw sparklines and as-of tiles; against an API without them it shows no sparklines and "Open balance today" tiles, as the harness's 404 and fallback cases show. fin.db2.in serves the new frontend only after a Docker rebuild, which this part does not do.
