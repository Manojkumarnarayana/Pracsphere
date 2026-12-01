# Feature Upgrade 3: Finance Home to enterprise grade (summary)

Date: 2026-10-21. Prompt: `prompts/featureupgrade3/00-CONTEXT.md` + parts 01-05. Spec: APP-01 (HOME-1..13), `spec/11` (Finance Home row, GAP-HOME-02..15). No migration. 19 commits, `4786c387e` .. the FU3-05 5.4 commit, none pushed.

| Part | Doc | What changed |
| --- | --- | --- |
| 01 Shell and tokens | `FU3-01-SHELL-AND-TOKENS.md` | App split into helpers and components, vitest, the mocked screenshot harness; design tokens (WCAG AA, no raw colours); grouped collapsible sidebar with per-app icons from `SUITE_APPS`; header with breadcrumb and user menu; app icons in the shared Apps menu; bottom app grid removed |
| 02 Periods and KPIs | `FU3-02-PERIODS-AND-KPIS.md` | Opens on the current period; period listbox with status chips; past-open-periods notice; one date format and "Live · as of"; KPI deltas, 6-period sparklines, whole-tile links, compact INR; data-sanity hints |
| 03 Work queue and setup | `FU3-03-WORK-QUEUE-AND-SETUP.md` | One severity per Needs attention tile (bands in `rules.ts`), ordered tiles with icon + label, All clear row, critical-items bell; Setup gaps as an onboarding card with `blocking` |
| 04 Recent activity | `FU3-04-RECENT-ACTIVITY.md` | Actor on each event, readable labels for audit codes, outcome in words, relative times, consecutive repeats grouped |
| 05 Palette and quality | `FU3-05-PALETTE-AND-QUALITY.md` | Ctrl+K command palette (apps, sections, work, setup, customers); per-section loading / empty / error states with Retry; 12-column grid, landmarks, 4 / 8 px spacing, tablet layout; axe-core pass (0 violations) |

## Additive backend fields (all read only, on `GET /api/v1/finance-home/summary` unless noted)
| Field | Part | Meaning | Test |
| --- | --- | --- | --- |
| `viewer{display_name, email, roles[]}` | 01 (1.4) | The caller's name, e-mail and the names of the active roles they hold for this company (`modules/finance_home/viewer.py`, `FinanceHomeViewer`) | TT-FU3-01-01..02 |
| `generated_at` | 02 (2.2) | When the server built the answer, ISO 8601 UTC with zone; `as_of` stays a date | TT-FU3-02-01 |
| `work_queue.unreconciled_bank_oldest_date` | 03 (3.1) | Earliest transaction date of the bank lines counted in `unreconciled_bank_items` | TT-FU3-03-01 |
| `work_queue.pending_approvals_oldest_at` | 03 (3.1) | Earliest `requested_at` of the approvals counted in `pending_approvals` | TT-FU3-03-02 |
| setup-gap item `blocking` (summary and `GET /finance-home/setup-gaps`) | 03 (3.3) | The check's gap makes the product refuse something (walk-in GST, cash account, each document series) | UT-FU3-03-01..02, TT-FU3-03-03 |
| `recent_activity[].actor_name` | 04 (4.1) | The event actor's display name, null = system ("System") | TT-FU3-04-01 |

None was skipped. No new route, table or migration; `check_route_permissions` passed in each part that touched the backend. The dev API (8050) and the Docker stack (fin.db2.in) need a restart / rebuild to serve these fields and the new frontend; neither was restarted by the upgrade.

## GAP-HOME items (all in `spec/11`)
| ID | Item | From |
| --- | --- | --- |
| GAP-HOME-02 | Paged, filtered audit-log view (then "View full audit log →") | FU3-04 |
| GAP-HOME-03 | KPI series endpoint (one call for deltas and sparklines) | FU3-02 |
| GAP-HOME-04 | Billing open AR vs ledger receivables reconciliation figure | FU3-02 |
| GAP-HOME-05 | PracClose deep link to a period | FU3-02 |
| GAP-HOME-06 | Per-section freshness (HOME-9 `source_updated_at`) | FU3-02 |
| GAP-HOME-07 | Severity bands as entity settings | FU3-03 |
| GAP-HOME-08 | Notification centre for critical items (not Pulse governance) | FU3-03 |
| GAP-HOME-09 | User preferences API | FU3-03 |
| GAP-HOME-10 | Ages for overdue AR / AP and import exceptions | FU3-03 |
| GAP-HOME-11 | Actor id on recent activity | FU3-04 |
| GAP-HOME-12 | Server-side audit labels | FU3-04 |
| GAP-HOME-13 | Invoice and customer search endpoint (palette Invoices group) | FU3-05 |
| GAP-HOME-14 | Dark mode (CSS-only for Finance Home; `packages/ui/suite.css` first) | FU3-05 |
| GAP-HOME-15 | ESLint | FU3-05 |

GAP-HOME-01 (setup gaps checklist) is Feature Upgrade 2 and closed.

## Files changed across the upgrade
Frontend, `apps/finance-home/`:
- `package.json` (vitest 5.0.2, `test` / `typecheck` scripts; `@axe-core/playwright` 4.13.0 dev), `vite.config.ts`, `tests/screens.mock.cjs` (mocked screenshot + behaviour + axe harness).
- `src/main.tsx`, `src/app/App.tsx`, `src/app/api.ts`, `src/app/types.ts`, `src/app/suite.ts`, `src/app/storage.ts`.
- Pure helpers and their tests: `format.ts` (+ `format.test.ts`, `format.relative.test.ts`), `storage.test.ts`, `periods.ts`, `kpiDelta.ts`, `rules.ts`, `severity.ts`, `workQueue.ts`, `setupCard.ts`, `auditLabels.ts`, `activity.ts`, `palette.ts`, `loadState.ts` (each with `*.test.ts`).
- Components: `CommandPalette.tsx`, `ContextPanel.tsx`, `Header.tsx`, `KpiTile.tsx`, `NeedsAttention.tsx`, `NotificationsBell.tsx`, `PeriodPicker.tsx`, `RecentActivity.tsx`, `SectionState.tsx`, `Sidebar.tsx` (+ `navSections.test.ts`), `Sparkline.tsx`, `UserMenu.tsx`, `WorkTile.tsx`, `icons.tsx`; `MetricCard.tsx` was added in 01 and removed in 03. `src/features/SetupGaps.tsx`.
- Styles: `src/styles/tokens.css`, `src/styles/index.css`, `src/styles/tokens.test.ts`.

Shared, `packages/ui/src/`: `SuiteBar.tsx` (`SUITE_APPS` group + icon, `SUITE_GROUPS`, launcher icons), `icons.tsx` (`AppIcon`), `auth/AuthGate.tsx` (`badge` prop, default unchanged), `index.ts`.

Backend: `app/api/finance_home.py`, `app/modules/finance_home/viewer.py`, `setup_gaps_logic.py`, `setup_gaps_schemas.py`, `setup_gaps_service.py`; tests `tests/pam/technical/test_fu3_01_viewer.py`, `test_fu3_02_generated_at.py`, `test_fu3_03_work_queue_ages.py`, `test_fu3_04_activity_actor.py`, `tests/pam/unit/test_fu3_03_setup_gap_blocking_logic.py`.

Docs and spec: `docs/architecture/FU3-01..05-*.md`, this file, `docs/architecture/fu3-screens/` (before / after screenshots per part, axe JSON), `spec/APP-01-FINANCE-HOME.md`, `spec/11-IMPLEMENTATION-STATUS-AND-GAPS.md`, `pnpm-lock.yaml`.

## Checks at the end
- `pnpm --filter @pracfinance/finance-home test`: 15 files, 138 tests passed. `pnpm --filter @pracfinance/finance-home build` passed. The all-apps build last ran in Part 01 (the only part that changed `packages/ui`).
- Mocked harness, Part 05: 34 of 34 behaviour checks in each auth mode; axe-core WCAG 2.0 / 2.1 A + AA: 0 violations in five states, both modes. Parts 03 and 04 behaviour checks re-run against the final layout: 8 / 8 and 9 / 9.
- No linter exists in the repository; none was run (GAP-HOME-15).
