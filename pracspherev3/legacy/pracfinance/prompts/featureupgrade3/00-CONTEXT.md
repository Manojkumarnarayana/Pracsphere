# Feature Upgrade 3 - Finance Home to enterprise grade: shared context

Paste this file first, then ONE part file (01..05). Run the parts in order, one session each. Every part ends with a report and waits for review.

## Stack (read before anything else)
PracFinance (fin.db2.in). Backend: **Python 3.13 / FastAPI / SQLAlchemy async / PostgreSQL**, raw SQL migrations in `backend/migrations/NNN_name.sql` (take the next free number at the time; this upgrade should need none). Frontend: one Vite 6 + React 19 + TypeScript app per module under `apps/`; Finance Home is `apps/finance-home` (`@pracfinance/finance-home`, dev port 5410). Shared chrome and auth are in `packages/ui` (`SuiteLauncher`, `SuiteShell`, `SUITE_APPS`, `AuthGate`, `suite.css`). Read `CLAUDE.md`, `spec/APP-01-FINANCE-HOME.md`, `spec/11-IMPLEMENTATION-STATUS-AND-GAPS.md` and `docs/architecture/FU2-11-SETUP-CHECKLIST.md` first. `CLAUDE.md` hard rules win over anything here.

## What Finance Home really is today (checked 2026-10-21)
The original request assumed sub-components and design tokens that do not exist. Work from this:

| Area | Today | Where |
| --- | --- | --- |
| Whole page | One 626-line component: sidebar, header, context panel, At a glance, Needs attention, Close readiness, Pending approvals, Import exceptions, Recent activity, Finance apps grid | `apps/finance-home/src/app/App.tsx` |
| Setup gaps | The only feature component; dismiss / undismiss with a reason | `src/features/SetupGaps.tsx` |
| API client / types | `FinanceApi` (`/finance-home/context`, `/summary`, `/setup-gaps`, `/setup/entities`, `/setup/periods`, `/pulse/dashboard`) | `src/app/api.ts`, `src/app/types.ts` |
| Styles | Plain CSS with **hard-coded hex everywhere**, no CSS variables, **no dark mode** | `src/styles/index.css`, `packages/ui/src/suite.css` |
| Icons | Unicode glyphs (`⌂`, `›`, `✓`); no icon library in any app | - |
| Summary backend | `GET /api/v1/finance-home/summary` | `backend/app/api/finance_home.py` |
| Setup gaps backend | `setup_gaps_logic.py` / `_service.py` / `_schemas.py` | `backend/app/modules/finance_home/` |
| KPIs | `GET /api/v1/pulse/dashboard?legal_entity_id&from_date&to_date` -> revenue, expenses, net_profit, assets, liabilities, equity, cash_balance, receivables, payables (numbers) | `backend/app/api/pulse.py` |
| Signed-in user | `AuthGate` renders a floating `pf-auth-badge` with `display_name || subject` (that is the bare "mail" label) on every app; `AuthUser` = id, subject, display_name, email, organisation_id - **no role** | `packages/ui/src/auth/AuthGate.tsx`, `session.ts` |
| Tests / lint | finance-home has **no test runner and no ESLint**; the repo has no ESLint at all. `apps/company` and `apps/automate` use `vitest` 5.0.2; `apps/automate` has `@playwright/test` 1.61.0 | `apps/*/package.json` |

Facts the parts rely on:
- Period status values are `open`, `soft_locked`, `hard_closed` (`accounting/models.py` `PeriodStatus`). There is no "future" status; "Future" is derived (start_date > today). Status changes are made in PracClose / `PATCH /setup/periods/{id}/status`; Finance Home never changes them.
- `summary.period` is already the period containing today. The page shows an old period because `App.tsx` prefers the `pracfinance.periodId` stored in localStorage over it.
- `summary.as_of` is a **date only** (`date.today().isoformat()`), not a timestamp.
- `recent_activity[]` has id, action, outcome, resource_type, resource_id, created_at - **no actor**. `AuditEvent.actor_user_id` exists (NULL = system) and `SecurityUser.display_name` holds the name.
- There is **no audit-log screen** in any app. `GET /security/audit-events` exists but is unbounded and unpaged.
- There is **no user-preferences API** (Pulse "preferences" are notification preferences, do not reuse them) and **no global search API**. `GET /billing/customers?legal_entity_id` lists customers; `GET /billing/invoices` returns up to 2000 rows and is not a search.
- Setup gap items carry `area` (bank / billing / cash), `app`, `app_name`, `status` (gap / ok / dismissed / unavailable), `count`, `detail`, `link`, `can_dismiss`, `dismissal`. There is **no `blocking` flag**; the number of items is not fixed at 9 (document_series adds one row per document type).
- The suite has **19 apps** plus Home (`SUITE_APPS` and the `modules` list in `App.tsx`, kept in step by hand). The sidebar respects `summary.available_modules` (apps the person may not view are hidden) - keep that.

## Rules for every part
- **Keep everything that works today**: organisation / entity / period pickers, the header-mode `X-User-Subject` box, Refresh, Close readiness, Pending approvals, Import exceptions, setup-gap dismiss / undismiss with a reason, per-module visibility, every existing link and API call. Moving something is fine; dropping it is not.
- **Backend changes are allowed only as additive, read-only fields** on existing Finance Home responses (no new tables, no migrations, no changed meanings). Each one gets a response-model update, a pytest, a line in `spec/APP-01` section 4, and is named in the report. Anything bigger (new endpoint, search, audit-log screen) is **not** built: list it in the report as a proposed `GAP-HOME-NN`.
- Scope every backend query by `organisation_id` and `legal_entity_id` and by the person's permissions, like the existing summary does.
- Money from the API is a string or number; parse it once in a helper, never do float arithmetic on amounts you display as exact (deltas and percentages may be computed as numbers). Keep Indian grouping (`Intl.NumberFormat('en-IN')`).
- Display-only thresholds (data-sanity hints, work-queue severity bands) live in **one** frontend module (`src/app/rules.ts`) as named constants - they colour tiles, they never gate an action. Thresholds that already exist as entity settings (e.g. `bank_coverage.stale_days`) are read from the API, not duplicated.
- No new runtime dependency without a reason in the report. Icons: a small local inline-SVG set (`src/components/icons.tsx`), not an icon package. Charts (sparklines): inline SVG, no chart library.
- `localStorage` access goes through one helper wrapped in try/catch; keys are namespaced `pracfinance.home.*` and include the user id where the value is per person.
- Changes in `packages/ui` affect all 20 apps: keep them backwards compatible (new props default to today's behaviour) and build every app that imports the changed export.
- Do not invent numbers. The sample figures in the request (₹19,13,759, "24 periods", "9 gaps", "Jul 2026") came from one screenshot; tests use fixtures, never those literals.

## Tests and checks
- Part 01 adds `vitest` 5.0.2 to finance-home (`"test": "vitest run"`, same setup as `apps/company`). Pure helpers (`rules.ts`, `format.ts`, `auditLabels.ts`, `severity.ts`, `kpiDelta.ts`) get unit tests.
- Every part: `pnpm --filter @pracfinance/finance-home build` (this is the type-check: `tsc -b && vite build`) and `pnpm --filter @pracfinance/finance-home test` pass. If `packages/ui` changed: `pnpm build` (all apps) passes.
- Backend fields: pytest on the throwaway test DB, never the dev DB (127.0.0.1:5440) or the Docker DB; smoke on a second uvicorn on 8051, not 8050. `python -m scripts.check_route_permissions` still passes.
- Screenshots: Playwright against a local Vite dev server with **mocked API responses** (the fully-mocked harness pattern used elsewhere in the repo), at 1280, 1440 and 1920 px wide and a tablet width (820 px). Save them under `docs/architecture/fu3-screens/` as `<part>-<width>-before.png` / `-after.png`. Do not crawl fin.db2.in.
- There is no linter in the repo; do not add ESLint in this upgrade (say so in the report instead of claiming a lint run).

## Definition of done (every part)
1. One reviewable commit per numbered item in the part. Do not push.
2. Update `spec/APP-01-FINANCE-HOME.md` (capabilities, section 4 API for any new field, section 5 screen) and `spec/11` in the same change; add `docs/architecture/FU3-NN-<NAME>.md` (Why / What was built / Decisions / Tests / Manual check).
3. Report: files changed, backend fields added, tests and builds run with results, screenshots, proposed GAP-HOME items for anything not built, and a short manual check on the NIVAH entity (read only).
4. If a backend field was added: the dev API (8050) and the Docker stack need a restart / rebuild to show it - say so; do not restart them yourself.
5. If something in a part contradicts the code, stop and ask - do not silently pick one.
