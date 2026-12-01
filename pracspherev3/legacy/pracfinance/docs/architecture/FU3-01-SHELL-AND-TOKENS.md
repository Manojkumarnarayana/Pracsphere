# Feature Upgrade 3, Part 01: Finance Home foundations, navigation and shell

Date: 2026-10-21. Spec: APP-01 (HOME-1, HOME-8, HOME-11, HOME-12). Prompt: `prompts/featureupgrade3/01-SHELL-AND-TOKENS.md`. No migration.

## Why
Finance Home was one 626-line component with hard-coded colours, Unicode glyphs for icons, no test runner, a flat 20-item sidebar, a floating sign-in badge and three copies of the app list (sidebar, Apps menu, bottom grid) whose two-letter "icons" collided (Cost, Connect and Company all "CO"). Parts 02-05 need a base to build on: helpers that can be unit-tested, design tokens, an icon set and a real header.

## What was built
### 1.1 Foundations
- `vitest` 5.0.2 and `test` / `typecheck` scripts in `apps/finance-home/package.json` (the `apps/company` setup: `vitest run`, tests next to the code; `vite.config.ts` adds `test: { css: true }` in 1.2 so the token test can read the stylesheets).
- `App.tsx` split without changing behaviour: `src/app/format.ts` (`toAmount` parses an API amount once; `money`, `compactMoney` in Indian units, `timeLabel`, `shortDate`, `shortId`, `humanType`, `initials`), `src/app/storage.ts` (the only localStorage access, every call in try/catch; suite-wide keys keep their names, Finance Home keys are `pracfinance.home.*` with the user id for per-person values), `src/app/suite.ts` (module links), and `src/components/` `Sidebar`, `Header`, `ContextPanel`, `MetricCard`. Data loading stays in `App.tsx` with the effect dependencies untouched (the comment above the dashboard effect still applies).
- `tests/screens.mock.cjs`: screenshots against a fully mocked API (synthetic figures only) with the Playwright that `apps/automate` pins. The split was checked pixel for pixel against the before screenshots (identical at 1280 / 1920 / 820; a 2 px anti-aliasing difference at 1440 on the status dot).

### 1.2 Design tokens
- `src/styles/tokens.css` (imported before `index.css`) defines custom properties on `:root`: surfaces, text (body / strong / secondary / tertiary / muted / on-brand), borders (decorative, divider, control), brand and focus, info / warning / critical / success each with a text, a background, a border and an accent colour, the dark sidebar, spacing on a 4 / 8 px scale (`--space-1` 4px .. `--space-10` 40px), radius, shadows, a type scale and weights, the sidebar widths, and a `.tabular-nums` utility (KPI values and list metadata use tabular figures).
- `src/styles/index.css` has no raw colour left: every hex, `rgba()` and `white` reads a token, and the common font sizes and radii read the scale. A unit test fails if a raw colour comes back.
- Dark mode is **not** shipped (the suite has none). A later theme overrides the same names in one `@media (prefers-color-scheme: dark)` block guarded by `:root:not([data-theme="light"])` plus `:root[data-theme="dark"]`; no rule elsewhere changes. The comment at the top of `tokens.css` says so.
- `packages/ui/suite.css` (shared by all 20 apps) keeps its hex values: tokenising it is not needed for this part and every other app would have to be re-checked.

Contrast of every text / background and UI / background pair (checked by `src/styles/tokens.test.ts`, WCAG 2.1 relative luminance; 4.5:1 for text, 3:1 for control borders, focus rings and status accents):

| Foreground | Background | Ratio | Needs |
| --- | --- | --- | --- |
| --color-text #172033 | --color-surface #ffffff | 16.27:1 | 4.5:1 |
| --color-text #172033 | --color-canvas #f4f6fa | 15.04:1 | 4.5:1 |
| --color-text-strong #101828 | --color-surface #ffffff | 17.75:1 | 4.5:1 |
| --color-text-secondary #344054 | --color-surface #ffffff | 10.46:1 | 4.5:1 |
| --color-text-secondary #344054 | --color-surface-sunken #f2f4f7 | 9.49:1 | 4.5:1 |
| --color-text-tertiary #475467 | --color-surface #ffffff | 7.69:1 | 4.5:1 |
| --color-text-tertiary #475467 | --color-surface-sunken #f2f4f7 | 6.98:1 | 4.5:1 |
| --color-text-muted #667085 | --color-surface #ffffff | 4.97:1 | 4.5:1 |
| --color-text-muted #667085 | --color-surface-subtle #f9fafb | 4.76:1 | 4.5:1 |
| --color-text-muted #667085 | --color-canvas #f4f6fa | 4.60:1 | 4.5:1 |
| --color-text-muted #667085 | --color-surface-sunken #f2f4f7 | 4.51:1 | 4.5:1 |
| --color-on-brand #ffffff | --color-brand #155eef | 5.41:1 | 4.5:1 |
| --color-brand #155eef | --color-surface #ffffff | 5.41:1 | 4.5:1 |
| --color-brand-text #175cd3 | --color-brand-bg #eff4ff | 5.43:1 | 4.5:1 |
| --color-info-text #175cd3 | --color-info-bg #eff4ff | 5.43:1 | 4.5:1 |
| --color-success-text #027a48 | --color-success-bg #ecfdf3 | 5.13:1 | 4.5:1 |
| --color-success-text #027a48 | --color-surface #ffffff | 5.41:1 | 4.5:1 |
| --color-warning-text #b54708 | --color-warning-bg #fffaeb | 5.20:1 | 4.5:1 |
| --color-warning-text #b54708 | --color-surface #ffffff | 5.43:1 | 4.5:1 |
| --color-critical-text #b42318 | --color-critical-bg #fef3f2 | 6.05:1 | 4.5:1 |
| --color-critical-text #b42318 | --color-surface #ffffff | 6.57:1 | 4.5:1 |
| --color-nav-text #c8ced8 | --color-nav-bg #101828 | 11.22:1 | 4.5:1 |
| --color-nav-text-active #ffffff | --color-nav-bg-active #1d2939 | 14.70:1 | 4.5:1 |
| --color-nav-text-muted #98a2b3 | --color-nav-bg #101828 | 6.89:1 | 4.5:1 |
| --color-nav-brand-mark-text #101828 | --color-nav-brand-mark-bg #ffffff | 17.75:1 | 4.5:1 |
| --color-border-control #8a94a6 | --color-surface #ffffff | 3.06:1 | 3:1 |
| --color-focus #155eef | --color-surface #ffffff | 5.41:1 | 3:1 |
| --color-focus-on-dark #84adff | --color-nav-bg #101828 | 7.95:1 | 3:1 |
| --color-nav-accent #84adff | --color-nav-bg-active #1d2939 | 6.58:1 | 3:1 |
| --color-success-accent #079455 | --color-surface #ffffff | 3.91:1 | 3:1 |
| --color-warning-accent #dc6803 | --color-surface #ffffff | 3.49:1 | 3:1 |
| --color-critical-accent #f04438 | --color-surface #ffffff | 3.76:1 | 3:1 |
| --color-info-accent #155eef | --color-surface #ffffff | 5.41:1 | 3:1 |

Three colours changed to meet AA (a visible but small change): the old faint text `#98a2b3` (2.6:1 on white; row timestamps, empty states, the setup-gap app name) now uses `--color-text-muted` `#667085`; status stripes and the status dot use darker accents (`#079455` for `#12b76a`, `#dc6803` for `#fdb022` / `#f79009`); input, select and secondary-button borders use `--color-border-control` `#8a94a6` (was `#d0d5dd`, 1.5:1). The blocked close-check badge uses the critical pair (`#b42318` on `#fef3f2`) instead of its own orange. Card and panel outlines (`--color-border`) stay light: they are decorative, the text inside carries the meaning.

### 1.3 Sidebar
- `packages/ui`: `SUITE_APPS` entries gain a 4th and 5th element, `group` and `icon` (`[label, slug, description, group, icon]`), so every existing `[label, slug, description]` destructuring is unchanged; `SUITE_GROUPS` lists the sections in order; `AppIcon` (`src/icons.tsx`) is a local inline-SVG set with one icon per app plus Home (no icon package). Exported from `@pracfinance/ui`.
- Finance Home's `modules` list is now `SUITE_APPS` itself (`src/app/suite.ts`), so the two hand-kept copies are one.
- `src/components/Sidebar.tsx`: Overview (Home), Record (Ledger, Bank, Cash, Billing, Payables, Expenses, Inventory, Assets), Comply & close (Close, Tax, Company, Financials), Plan & analyse (Cost, Plan, Flow, Pulse, Group), Integrate (Connect, AutoMate). Apps the person may not view (`available_modules`) stay hidden and a section with none left is not shown (`navSections`, unit-tested). Each section is a `role="group"` labelled by its heading; icons are `aria-hidden`, the text label is always in the DOM. Home carries `aria-current="page"`.
- Collapse: a toggle button (`aria-expanded`, `aria-controls`) switches to icons only; labels and section headings become visually hidden but stay for screen readers; hovering or focusing an item shows its label in a tooltip (fixed-positioned so the sidebar keeps scrolling on short screens). The choice is remembered per person under `pracfinance.home.<user id>.sidebar.collapsed` (the subject in header mode). At 820 px and below the sidebar becomes the horizontal strip it was, without the toggle or section labels.
- Keyboard: every item is a link in DOM order (Tab / Shift+Tab, Enter follows), with a 2 px focus ring in `--color-focus-on-dark` (7.95:1 on the sidebar).

### 1.4 Header
- Breadcrumb `PracFinance / Finance Home` (`nav aria-label="Breadcrumb"`, the current page `aria-current`) above the title; the old "Cross-suite finance control centre" eyebrow made way for it.
- The Apps launcher, Refresh (now with an icon) and the freshness indicator (green dot / amber while refreshing, `role="status"`) stay.
- User menu (`src/components/UserMenu.tsx`): a pill button (initials avatar + display name, `aria-haspopup`, `aria-expanded`) opens a panel with the name, e-mail, organisation name (the selected organisation), the first role for this company with `+N` (the rest in a tooltip, also focusable and read out), and Sign out (`authSession().signOut()`). Escape and an outside click close it; Escape returns focus to the button. Header mode (development, no sign-in) shows the subject as the name and no Sign out; the `X-User-Subject` box stays.
- `packages/ui` `AuthGate` gains `badge` (default `true`, so the other 19 apps are unchanged); Finance Home passes `badge={false}`.
- **Backend (additive, read only):** `GET /api/v1/finance-home/summary` gains `viewer{display_name, email, roles[]}` (`backend/app/modules/finance_home/viewer.py`, Pydantic model `FinanceHomeViewer`): the caller's own `security_users` name and e-mail and the sorted, distinct names of the active roles they hold for this company: organisation-wide assignments plus assignments on this entity (the same assignments `has_permission` honours), only roles of the caller's organisation, active role and active assignment. One query, no table, no migration. The frontend type marks it optional, so the page still works against an API without it (roles then show "No role for this company").
- No bell and no command-palette button were added (Parts 03 / 05): no dead buttons.

### 1.5 Suite launcher
- The shared `SuiteLauncher` (the Apps menu, used by every app) draws each app's `AppIcon` from `SUITE_APPS` instead of `label[0]` (Cash, Close, Cost, Connect and Company were all "C"). The Finance Home tile uses the Home icon instead of "F". Tile size and colours in `suite.css` are unchanged.
- Finance Home's bottom "Finance apps" grid is removed, with its CSS. It was the third copy of the app list, and its `name.slice(0, 2)` made Cost, Connect and Company all "CO". **Every link it held is still reachable.** Each grid card was one of the apps the person may view (`available_modules`), and the sidebar lists exactly that set, with the same filter and the same `moduleUrl(slug)` link. The Apps menu lists all 19 apps plus Home. No link existed only in the grid.
- Finance Home's header sits at the right edge, so the Apps popover there opens leftwards (`.top-actions .sb-popover { left: auto; right: 0 }` in finance-home's CSS). The shared positioning is unchanged for the other apps.

## Decisions
The user delegated small choices. These were taken where the part and the code differ:
1. **The summary has no response model.** `GET /finance-home/summary` returns a plain dict with no `response_model`. A model for the whole response could drop fields, so only the new part has a Pydantic model (`FinanceHomeViewer`, put into the dict with `model_dump()`). The TypeScript type stays the contract for the rest.
2. **Roles are the role names of the caller's organisation, organisation-wide plus this entity.** Only active roles and active assignments count; names are distinct and sorted case-insensitively. The menu shows the first one plus "+N", with the rest in a tooltip. There is no "primary role" concept to pick from.
3. **Icons live in `packages/ui`** (`AppIcon`), not only in `src/components/icons.tsx`, because the shared launcher (1.5) needs them. `src/components/icons.tsx` re-exports `AppIcon` and adds Finance Home's interface icons (collapse, expand, refresh, chevron, sign out).
4. **`SUITE_APPS` keeps its tuple shape.** Group and icon are appended rather than turning it into an object list, so the other apps' code is untouched; `as const satisfies` keeps the literal types.
5. **Collapsed tooltips are a fixed-positioned element** set on hover and focus. A CSS `::after` needed `overflow: visible`, which cut off the lower items on a 900 px screen.
6. **Per-person keys are wiped when a different person signs in.** `rememberSubject` (packages/ui) already forgets every `pracfinance.*` key, `pracfinance.home.<user>.*` included, when the person or organisation changes. That is kept for privacy on a shared browser; the person simply chooses the collapsed state again.
7. **The breadcrumb replaces the "Cross-suite finance control centre" eyebrow.** "PracFinance" is plain text because Finance Home is the suite's home, so a link would point at the same page.
8. **The contrast fixes change three colours slightly**: faint text, status accents and control borders (see 1.2). The blocked close-check badge now uses the critical pair.
9. **Spacing tokens are defined and used by the new sidebar, header and user-menu rules.** Existing rules keep their pixel values (9, 11, 13 px and so on), so the data sections do not move in this part; later parts can move them to the scale as they rework each section.
10. **Refresh stays clickable while loading**, as before. The freshness text is a `role="status"` region.
11. **Not changed in this part:** the "Open PracClose" heading link style, the period preference bug (the stored period wins over the current one, 00-CONTEXT) and the data sections. These start in Part 02.

## Tests
- `pnpm --filter @pracfinance/finance-home test`: 4 files, 46 tests passed.
  - `format.test.ts`: 5.
  - `storage.test.ts`: 3.
  - `tokens.test.ts`: 34 (33 contrast pairs plus "no raw colours").
  - `navSections.test.ts`: 4 (grouping and order; hidden apps and empty sections; before the summary loads; one unique, known icon per app).
- `pnpm --filter @pracfinance/finance-home build` (`tsc -b && vite build`) passed.
- `pnpm --filter "@pracfinance/*" build` passed: all 20 apps built. It was needed because `packages/ui` changed in 1.3, 1.4 and 1.5. The root `pnpm build` script's `--filter './apps/*'` matched no project when run from Git Bash on this box; the `@pracfinance/*` filter builds the same 20 apps.
- Backend tests ran on the throwaway `pracfinance_pam_test` only. `tests/pam/technical/test_fu3_01_viewer.py` ran in one invocation with `test_fu2_11_setup_gaps.py` and `test_pam003_access.py`: 25 passed.
  - TT-FU3-01-01: name, e-mail, organisation-wide and this-entity roles; no role from another entity; no inactive role or assignment.
  - TT-FU3-01-02: the answer is always about the caller, the e-mail may be null, and another person's roles never appear.
- `python -m scripts.check_route_permissions`: passed (no new route).
- Smoke: a second uvicorn on 127.0.0.1:8051 (not the user's 8050), GET only, stopped afterwards.
- The repository has no linter; none was added or run.
- Screenshots are in `docs/architecture/fu3-screens/`, taken with `tests/screens.mock.cjs` against a fully mocked API with synthetic data:
  - Before: `01-{1280,1440,1920,820}-before.png`.
  - After, signed in: `01-{1280,1440,1920,820}-after.png`.
  - After, header mode: the same names with `-after-header`.
  - `01-1440-after-collapsed.png`: the icon-only sidebar, with keyboard focus on Bank showing its tooltip. Header mode has a collapsed view too.
  - `01-1440-after-apps-menu.png`, `01-1440-after-user-menu.png` and `01-1440-after-header-user-menu.png`.

## Manual check
NIVAH (organisation c575e747-..., entity 569d0418-5342-4220-98c8-10d4c48e7d1c). Read only, 2026-10-21, on the 8051 smoke server against the dev database.
- `GET /finance-home/summary` as `nivah.admin` returns `viewer = {display_name: "Nivah Administrator", email: null, roles: ["PracAutoMate administrator"]}`, period Oct 2026 and 3 open setup gaps.
- This person may view Ledger, Bank, Close, Tax, Pulse, Connect, AutoMate, Company and Financials. The sidebar therefore shows Record (Ledger, Bank), Comply & close (Close, Tax, Company, Financials), Plan & analyse (Pulse) and Integrate (Connect, AutoMate).
- The user menu shows "NA Nivah Administrator", the organisation and the role "PracAutoMate administrator", with no e-mail line.
- The dev API (8050) and the Docker stack (fin.db2.in) need a restart or rebuild to serve `viewer` and the new frontend. Neither was restarted.
