# Part 01 - Period range maths and the range picker (request A1, A2 frontend)

## 1.1 Range maths in `packages/ui` (one commit)
Add `packages/ui/src/periodRange.ts` (exported from `index.ts`), pure, with vitest 5.0.2 as a devDependency of `packages/ui` (`"test": "vitest run"`):
- Types: `DateRange = { from: string; to: string }` (ISO `YYYY-MM-DD`, inclusive), `RangePreset = 'this_month' | 'last_month' | 'this_quarter' | 'last_quarter' | 'fy_to_date' | 'this_fy' | 'last_fy' | 'fy:<startYear>' | 'last_12_months' | 'custom' | 'month:<periodId>'`.
- Indian FY: 1 Apr - 31 Mar; label `FY 2025-26`. Quarters: Q1 Apr-Jun, Q2 Jul-Sep, Q3 Oct-Dec, Q4 Jan-Mar, label `Q2 FY 2026-27`.
- `presetRange(preset, today)`; "this month/quarter/FY" end at the period end (the KPI layer applies month-to-date, see 1.3); `fy_to_date` = 1 Apr -> today; `last_12_months` = the 12 whole months ending with the last complete month **plus** nothing of the running month (state this in the doc).
- `fyList(periods)` = FYs covered by the period list, newest first (feeds "Last FY" and older FYs).
- `validateCustomRange(range, booksStart, today)`: start <= end, span <= 5 years, start >= books start (earliest period start). Return a message, do not throw.
- `rangeLabel(range, preset)`: "FY 2025-26", "Q2 FY 2026-27", "FY to date", "Last 12 months", a period name for a month, else "01 Apr 2026 – 22 Oct 2026" (DD MMM YYYY, en dash).
- `periodsInRange(periods, range)` and `rangeStatusSummary` -> "12 periods · 9 open · 3 closed" (FU3 labels, counts of open / soft-locked / closed / future, zero counts omitted).
- `rangeToQuery` / `rangeFromQuery`: `?from=YYYY-MM-DD&to=YYYY-MM-DD&preset=...`; invalid or partial query -> `null` (caller falls back to the default). Never carry other state.
- Leap years (29 Feb 2028), FY boundary (31 Mar / 1 Apr), Jan-Mar belongs to the previous FY start year. All on local calendar dates, no `toISOString()` of local midnight.
Tests: preset maths for every preset at several "today"s incl. 1 Apr, 31 Mar and 29 Feb; FY/quarter labels; validation (order, 5-year limit, books start); URL round-trip; status summary.

## 1.2 `PeriodRangePicker` component in `packages/ui` (one commit)
- Trigger button shows `rangeLabel`; for a multi-period range a summary chip (`rangeStatusSummary`) with a tooltip listing the periods and their status.
- Popover (focus trapped, Escape closes and returns focus, `aria-expanded`/`aria-controls`, works at 820 px) with three tabs:
  - **Presets**: This month, Last month, This quarter, Last quarter, FY to date, This FY, Last FY, older FYs from `fyList`, Last 12 months, Custom range...
  - **Custom**: two-month calendar (keyboard: arrows, PageUp/PageDown month, Home/End, Enter picks start then end) + two DD/MM/YYYY text inputs kept in sync; inline validation message from `validateCustomRange`; Apply disabled while invalid.
  - **Months**: the single-period list with FU3's status chips (move/reuse the chip logic; finance-home's `periodChip` stays the source or is re-exported, not duplicated).
- Props: `periods`, `value: {range, preset}`, `onChange`, `today`, optional `modes` (default all three; Close-like screens can pass `['months']`), optional `booksStart` (default earliest period start). Styles in `suite.css` using existing tokens/classes (finance-home tokens stay in finance-home; scope picker CSS under `.pf-range-picker`).
- Hand-built; no library.

## 1.3 Use it on Finance Home + default selection (one commit)
- Replace finance-home's `PeriodPicker` usage in the context panel with `PeriodRangePicker` (keep the selected period's status chip; delete the old component only if nothing else uses it).
- State = `{range, preset}`; read from the URL query on load, write with `history.replaceState` on change (refresh / bookmark / share works; hash routing elsewhere is unaffected - keep the query before the hash).
- Default when the URL has none (replaces FU3's "period containing today" default): the **month of the latest posted transaction** (`summary.latest_posting_date`, added in Part 02 - until then fall back to the current month; code the fallback so Part 02 only has to supply the field). FU3's sessionStorage "picked by hand" memory is replaced by the URL; remove it and say so.
- Running month selected (range contains today and `to` > today) -> the page treats it as month-to-date: the effective `to` is today and the label adds "(month to date)". Same for this quarter / this FY. Put this in a pure `effectiveRange(range, today)` with tests.
- Old-open-periods banner and every other FU3 behaviour stay.
- This part keeps the KPI calls on the existing `/pulse/dashboard` with `from`/`to` = the effective range (it already takes dates); deltas/sparklines are rebuilt in Part 03. Make sure nothing still assumes "one period id" (e.g. history cache keys use the range).

Screenshots (1440): default, Last FY, a custom range, picker open on each tab; 820 picker open.
