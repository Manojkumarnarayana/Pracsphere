# Part 05 - Polish round 2 (request B1-B6) and wrap-up

## 5.1 Amount format (B1)
- Full Indian format (₹1,34,574) when the viewport is >= 1024 px; compact below that (FU3 switched at 1280 px *tile* width - change it to the 1024 px viewport, one `matchMedia` hook). Compact always has one decimal (₹1.3L, ₹1.0L, ₹2.3Cr - never "₹1L"); full value in a tooltip and the accessible name. Update `compactInr` + tests.

## 5.2 Work-queue severity (B2)
- If the setup gap `credit_terms` has status `gap`, cap the Overdue receivables tile at Warning and show "May be overstated — credit terms not set" (link to that gap's `link`).
- Remove the **Setup gaps** tile from the work queue (the Setup checklist card covers it); keep the command palette entry and the `#setup-gaps` anchor.
- Re-tune thresholds so normally at most 1-2 tiles are Critical; move every threshold into one exported config constant in `severity.ts`. Add a test with a realistic fixture (e.g. NIVAH-like counts from a read-only look at the summary shape, not live data) asserting <= 2 Critical. Document old -> new values.

## 5.3 Truncation and wrapping (B3)
- Every element with `text-overflow: ellipsis` gets a `title` (or tooltip) with the full text - grep the CSS for `ellipsis` and cover each; tile subtitles clamp at 2 lines (`-webkit-line-clamp: 2`) before truncating.
- "Open Connect →" style links never wrap: shorten to "Open →" with the app name in `aria-label`, or place under the heading.
- Recent activity / audit rows: actor's full name on its own line.

## 5.4 Close readiness (B4)
- Use Part 02's `close_progress`: "Sep 2026 close · 3 of 8 steps done", progress bar, next 2 steps (blocking marked), full-width card.
- Primary button: no run -> "Start close run", run exists -> "Continue close run"; both **link** to PracClose on that period (Part 04 deep link). Finance Home does not call `POST /close/runs` (it stays read only; preparing needs `close.prepare`, which PracClose enforces). Hide the button when `close` is not an available module.

## 5.5 Setup checklist (B5)
- "Why this matters" already exists for multi-sentence details; make sure **every** row whose full detail is longer than the one-line text shown gets it (check rows with one long sentence that is truncated) and none for rows with nothing more to say.

## 5.6 User menu (B6)
- Trigger: "Display Name · Role" (first role from `viewer.roles`, humanised; more roles in the menu) with initials from the name. No display name -> show the email and a "Set your name" link. There is no self-service profile screen: check whether any app/API lets a person set `display_name`; if none, the link goes nowhere useful - do not add it, propose `GAP-HOME-NN` "self-service display name" instead and show only the email.

## 5.7 Wrap-up
- Final screenshots at 1440: Home default period, Last FY, a custom range, picker open; plus 1024 and 820 for the amount format.
- `docs/architecture/FU4-SUMMARY.md` (parts, commits, fields/endpoints added, gaps, decisions vs the original request), spec/APP-01 + spec/11 final.
- Full report: files changed per phase, missing backend fields (GAPs), tests/builds, screenshots. Note: no linter in the repo.
