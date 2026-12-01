# PR-001-foundation — FRONTEND.md

## 1. Purpose

This document defines the frontend foundation for **PR-001 — Foundation** of **PracROC**.

The frontend foundation must provide a consistent, reusable, responsive, accessible, and enterprise-ready UI architecture for all future PracROC modules.

PR-001 must establish the shared frontend shell, navigation, routing, visual system, reusable components, API integration foundation, state handling, and error/loading patterns.

Business-specific screens belonging to later specifications must be implemented in their respective modules.

---

## 2. Frontend Goals

The frontend foundation must support: a reusable application shell, responsive layout, scalable navigation, versioned API integration, a consistent design system, reusable UI components, loading / empty / error states, route protection readiness, tenant-aware and permission-aware UI readiness, reusable tables, filters and forms, modal and drawer patterns, notifications, accessibility, performance, automated testing and production builds.

---

## 3. Technology: Recommended and As Built

| Recommended in the earlier draft | As built (`frontend/package.json`, source imports) |
| --- | --- |
| React, TypeScript, Vite | React 19, TypeScript 5, Vite 7; dev server on port 5190 (`vite.config.ts`) |
| React Router | `react-router-dom` is a dependency and is imported nowhere; routing is a hand-written hash router |
| Tailwind CSS or established styling system | Plain CSS tokens and `pr-*` classes in `src/styles/global.css` plus the Ant Design 5 theme. `tailwind.config.ts` exists; `tailwindcss` is not a dependency |
| TanStack Query | `@tanstack/react-query` 5, client in `src/app/queryClient.ts` |
| Zustand | `zustand` 5: `authStore`, `tenantStore`, `uiStore` |
| React Hook Form, Zod | installed, imported nowhere; forms use antd `Form` |
| Axios or shared API client | `axios`, `src/api/client.ts` |
| Vitest, React Testing Library | `vitest` 3, `@testing-library/react`, `jsdom` |
| — | `lucide-react` icons, `recharts` charts, `@fontsource-variable/inter`, `@ant-design/v5-patch-for-react-19` |

Unused dependencies as read: `react-router-dom`, `react-hook-form`, `zod`, `@tanstack/react-table`.

### Entry point as built

`src/main.tsx` imports the antd React 19 patch and renders `<AppProviders><App /></AppProviders>` inside `React.StrictMode`.

`src/app/AppProviders.tsx` is the only file that imports `@fontsource-variable/inter` and `../styles/global.css`, and the only place that mounts `QueryClientProvider`, antd `ConfigProvider` (with `theme`) and antd `App`. It is imported by `src/main.tsx` and `src/App.test.tsx`.

An earlier draft of this folder recorded that `main.tsx` did not mount the providers; that was corrected in the working tree before this review. The `frontend/dist/assets` folder present at review time (one JavaScript bundle, no CSS file) predates the change and is not evidence of the current build; no build was run in this review.

---

## 4. Structure: Recommended and As Built

The earlier draft recommended `src/app/App.tsx`, `src/app/router.tsx`, `src/app/providers.tsx`, `src/components/{common,layout,forms,tables,feedback}`, `src/features/foundation`, `src/lib/{api,query,utils}` and `src/stores`. **That layout was not built** and remains a recommendation only. The real tree:

```text
frontend/
├── index.html, vite.config.ts, vitest.config.ts, playwright.config.ts (empty), tsconfig.json
├── public/                logo.svg, manifest.json ({})
├── e2e/                   pr053-critical-navigation.spec.ts, pr053-shell-smoke.spec.ts
├── tests/                 e2e/, fixtures/, integration/, unit/ (all empty)
└── src/
    ├── main.tsx           entry point
    ├── App.tsx            route tables, resolvePage, sign-out
    ├── App.test.tsx
    ├── app/               AppProviders.tsx, queryClient.ts, hashRouter.ts, navigation.ts, theme.ts,
    │                      constants.ts, router.tsx (placeholder), permissions.ts (placeholder),
    │                      navigation.test.ts, routes.test.tsx
    ├── api/               client.ts, errors.ts (placeholder), one file per module
    ├── components/
    │   ├── navigation/    Sidebar.tsx, Topbar.tsx
    │   ├── command-palette/ CommandPalette.tsx
    │   ├── tenant/        TenantSelector.tsx (not rendered by the shell)
    │   └── ui/            12 primitives + index.ts
    ├── features/          auth/AuthBootstrap.tsx (PR-002 / PR-003),
    │                      notifications/useUnreadNotificationCount.ts
    ├── hooks/             useTenantQuery.ts
    ├── layouts/           AppLayout.tsx, AuthLayout.tsx, three placeholder layouts
    ├── pages/             dashboard/, shell/, and one folder per module
    ├── routes/            ProtectedRoute.tsx (PR-002)
    ├── store/             authStore.ts, tenantStore.ts, uiStore.ts
    ├── styles/            global.css (1,384 lines)
    ├── test/              setup.ts (matchMedia stub)
    └── utils/             format.ts, compliance.ts, complianceLifecycle.ts, csv.ts (downloadCsv),
                           apiError.ts (apiErrorMessage, apiErrorStatus), plus format.test.ts,
                           compliance.test.ts, complianceLifecycle.test.ts
```

Empty folders: `src/components/{access,cards,charts,dialogs,drawers,errors,filters,forms,status,tables,timeline}`, `src/assets`, `src/constants`, `src/schemas`, `src/types`, `src/api/generated`. `src/modules/*` contain README files only.

---

## 5. Routing As Built

`src/app/hashRouter.ts`: `useHash()` (subscribes to `hashchange` through `useSyncExternalStore`), `navigate(hash)` (sets `window.location.hash`), `parseHash(hash)` (splits `#search?q=abc` into `path` and `URLSearchParams`).

`src/App.tsx`: `resolvePage(hash)` strips a trailing slash, looks up `staticRoutes` (100 exact hashes), then tests `patternRoutes` (50 regular expressions built on `ID = '([0-9a-fA-F-]+)'`), and falls back to `<DashboardPage />`. `#logout` triggers `signOut()`. The rendered tree is `ProtectedRoute → AuthBootstrap → AppLayout → page`.

Part B describes a React Router `RouterProvider` (B.7) and a path-based route tree ending in `/404` (B.10); the built application has neither, using hash routes with a dashboard fallback instead.

Routes owned by PR-001:

| Hash | Page component | State |
| --- | --- | --- |
| empty, `#dashboard`, any unmatched hash | `pages/dashboard/DashboardPage.tsx` | Wired to the API |
| `#search` (optional `?q=`) | `pages/shell/GlobalSearchPage.tsx` | Wired to the API |
| `#notifications` | `pages/shell/NotificationsPage.tsx` | Wired to the API |
| `#organisations` | `pages/shell/SelectOrganisationPage.tsx` | Wired to the API |
| `#profile` | `pages/shell/UserProfilePage.tsx` | Wired to the API |
| `#logout` | none; clears tokens, the query cache and the hash | Built |

Sidebar entry: `{ key: 'dashboard', label: 'Dashboard', icon: Home, hash: '#dashboard' }` is the first of 25 groups in `navGroups` (`src/app/navigation.ts`). The four shell pages have no sidebar entry; they are reached from the top bar, the organisation switcher and the command palette. `resolveActiveNav(hash)` picks the group and child with the longest matching hash or prefix, so `#clients/new` highlights "Add Client" and `#financial-years/<id>` highlights Entities. A child may also carry a `pattern` regular expression for id-scoped routes (for example `#xbrl/<id>/mapping` selects "Mapping Workspace", `#templates/<id>` selects "Template Editor"); a pattern match beats any prefix match.

---

## 6. Shell As Built

**`layouts/AppLayout.tsx`** renders `Sidebar`, `Topbar`, the page inside `.pr-shell__content`, and `CommandPalette`. The collapsed state comes from `uiStore.sidebarCollapsed`.

**`components/navigation/Sidebar.tsx`**
- Brand link to `#dashboard` and a collapse toggle with a state-dependent `aria-label`.
- One `<nav aria-label="Main">`. A group without children is a link; a group with children is a button with `aria-expanded` that opens the group and navigates to its landing hash. Only one group is open; the open group follows the active route.
- `OrganisationSwitcher` at the bottom: antd `Dropdown` listing `tenantStore.tenants` plus "All organisations" (navigates to `#organisations`). Selecting another organisation calls `setActiveTenant` and `queryClient.clear()`.

**`components/navigation/Topbar.tsx`**
- Search button that opens the command palette (it is not a text input).
- Financial-year `Select` fed by `recentFinancialYears(6)`; the value is stored in `uiStore.financialYear`. No page reads the stored value.
- Notifications button → `#notifications`, with an unread-count badge (shows `99+` above 99) from `useUnreadNotificationCount()` (`features/notifications/useUnreadNotificationCount.ts`, refetched every 60 s).
- Help menu: command palette, `#search`, `#settings/system-health`.
- Account menu: `#profile`, `#organisations`, `#settings`, `#logout`. Shows the user's name and humanised tenant role.
- API calls: `getCurrentUser()` (`api/auth.ts`, query key `['me']`), `getTenantContext()` (`api/tenants.ts`, through `useTenantQuery(['tenant-context'])`) and `getUnreadNotificationCount()` (`api/notifications.ts`, `GET /api/v1/notifications/unread-count`).

**`components/command-palette/CommandPalette.tsx`**
- Opens on `Ctrl + K` / `Cmd + K` or from the top bar; antd `Modal` with a search input, a `role="listbox"` list and `role="option"` buttons; arrow keys move, Enter runs.
- Commands: five quick actions (`#clients/new`, `#entities/new`, `#mca/forms`, `#documents`, `#organisations`) plus one command per sidebar destination generated from `navGroups`.
- With no match, offers "Search for …" and navigates to `#search?q=<term>`.
- It makes no API call. It does not search records.

---

## 7. Screens

### 7.1 Dashboard — wired

`pages/dashboard/DashboardPage.tsx` (634 lines).

| Element | Data source (function, file) |
| --- | --- |
| Greeting with first name | `getCurrentUser` — `api/auth.ts` |
| Stat cards: Total Clients, Companies, LLPs, Open Tasks, Compliance Due, Overdue | `listClients` (`api/clients.ts`), `listEntities` (`api/entities.ts`), `listTasks` (`api/work.ts`), `listComplianceItems` (`api/compliance.ts`) |
| Compliance Status donut | `listComplianceItems`, bucketed by `complianceBucket()` in `utils/compliance.ts` |
| Filings This Month bar chart, Recent Filings table | `listFilings` — `api/filings.ts` |
| Upcoming Deadlines, Compliance Overview table | `listComplianceItems` |
| Recent Clients table | `listClients`, `listEntities` |
| My Tasks table | `listTasks`, filtered to the current user |
| Compliance Calendar and agenda | `listCalendarEvents({start_date, end_date})` — `api/complianceCalendar.ts` |
| Recent Activity | derived in the browser from filings, tasks and compliance items; no activity endpoint exists |

Actions: New Filing (`#mca/forms`, with a menu for annual, event and LLP filing), Add Company (`#entities/new`), Add Client (`#clients/new`), Upload Document (`#documents`). Every stat card navigates to its module. There is no form on this page.

Each list is fetched in full and aggregated in the browser. There is no dashboard summary endpoint.

### 7.2 Shell pages — wired

The four shell pages were placeholders when the first draft of this folder was written; in the working tree they are now wired to the API. They depend on backend routers owned by later batches (`backend/app/api/v1/search.py`, `notifications.py`, `tenants.py`, `auth.py`), not on PR-001 code. Their fidelity to the mock screens was not reviewed here.

| Page | What it renders | API functions |
| --- | --- | --- |
| `GlobalSearchPage.tsx` (288 lines) | Search input seeded from the `q` hash parameter (minimum `MIN_SEARCH_LENGTH` = 2 characters), result-type and entity filters, results grouped by kind (`entities`, `clients`, `directors`, `filings`, `documents`), recent searches kept in browser storage | `globalSearch` (`api/search.ts`, `GET /api/v1/search`), `listEntities` (`api/entities.ts`) |
| `NotificationsPage.tsx` (496 lines) | Tabs All / Unread / Critical / Warnings / Informational with counts, type, module, read-state and date-range filters, a detail panel, mark read / unread / all read | `getNotificationSummary`, `listNotifications`, `markNotificationRead`, `markNotificationUnread`, `markNotificationsRead`, `markAllNotificationsRead` (`api/notifications.ts`) |
| `SelectOrganisationPage.tsx` (364 lines) | Organisation directory (inactive ones included) with role and status filters; selecting one calls `tenantStore.setActiveTenant` and navigates to `#dashboard`; a "Create Organisation" modal | `listTenantDirectory`, `createTenant` (`api/tenants.ts`) |
| `UserProfilePage.tsx` (429 lines) | Account information, tabs Overview / Organisations / Security / Sessions, "Edit Profile" and "Change Password" modals, session revocation | `getCurrentUser`, `getCurrentSession`, `listSessions`, `revokeSession`, `updateProfile`, `changePassword` (`api/auth.ts`), `listTenantDirectory` (`api/tenants.ts`) |

`pages/settings/SystemHealthPage.tsx` (`#settings/system-health`, linked from the top bar's Help menu) is still a `PendingScreen` placeholder.

---

## 8. State and Caching

| Store / client | Persisted as | Content |
| --- | --- | --- |
| `authStore` | `pracroc-auth` in `localStorage`, or `sessionStorage` when "remember me" is off (`pracroc-remember`) | access and refresh tokens |
| `tenantStore` | `pracroc-tenant` in `localStorage` | `tenants`, `activeTenant` |
| `uiStore` | `pracroc-ui` in `localStorage` (`sidebarCollapsed`, `financialYear` only) | plus `commandPaletteOpen` in memory |
| `queryClient` | memory | `staleTime` 30 s, `retry` 1, `refetchOnWindowFocus` false |

`useTenantQuery(key, fn, options)` prefixes the key with `['tenant', tenantId]` and stays disabled until an organisation is selected.

`api/client.ts`: base URL `VITE_API_BASE_URL` or `http://127.0.0.1:8010`; 15-second timeout; the request interceptor adds `Authorization` and `X-Tenant-ID`; the response interceptor answers a 401 (outside `/api/v1/auth/`) by refreshing once through a shared in-flight promise and replaying the request, and clears the tokens when the refresh fails.

---

## 9. Loading, Empty and Error States As Built

- `QueryState` wraps content that depends on one or more queries: any error → antd `Alert` "Could not load <resource>." with a Retry button; any loading → `Skeleton`; otherwise the children.
- Dashboard tables pass `locale.emptyText`; lists use antd `Empty` or `ActivityList`'s `emptyText`.
- `AuthBootstrap` shows a full-screen `Spin` while the tenant list loads.
- Mutations report through antd `message`; module pages built during the mock-screen rebuild read the server's `detail` with `apiErrorMessage(error, fallback)` from `utils/apiError.ts` (string detail, or the first validation problem with its field). The shell pages do not use it: they show fixed texts, except a 409 "short name is already taken" message when creating an organisation and the server's string `detail` in the Change Password modal.
- There is no React error boundary, no global toast for failed mutations, and no not-found screen.

---

## 10. Permission-Aware UI As Built

None. `src/app/permissions.ts` is a placeholder (`export const permissions = {} as const`). The sidebar and command palette show every destination to every signed-in user; the server decides access. The top bar displays the role returned by `getTenantContext()` and does not act on it.

---

## 11. Mock Screens and Design System

| Mock (under `specs/mockscreens/`) | Prompt (under `specs/mockscreens/prompts/`) | Differences from the prompt |
| --- | --- | --- |
| `01-global-shell/1.5 main-dashboard.png` | `01-global-shell/main-dashboard.md` | No Organisation / Client / Entity / Owner filters; no "Pending Review", DSC-alert or KYC-alert widgets; no "Create Meeting" or "Check SRN" action; no due-date distribution chart |
| `01-global-shell/1.1 command-palette.png` | `01-global-shell/command-palette.md` | No commands for preparing AOC-4 / MGT-7, checking DIN or SRN, or creating a meeting. These must come from form definitions and module APIs, not from code in the palette |
| `01-global-shell/1.3 global-search.png` | `01-global-shell/global-search.md` | Wired (`GlobalSearchPage.tsx`); not compared with the prompt in this review |
| `01-global-shell/1.7 notifications-panel.png` | `01-global-shell/notifications-panel.md` | Wired as a full page (`NotificationsPage.tsx`), not a panel; not compared with the prompt in this review |
| `01-global-shell/1.9 select-organisation.png` | `01-global-shell/select-organisation.md` | Wired (`SelectOrganisationPage.tsx`); the sidebar's `OrganisationSwitcher` dropdown also switches organisation |
| `01-global-shell/1.10 user-profile.png` | `01-global-shell/user-profile.md` | Wired (`UserProfilePage.tsx`); not compared with the prompt in this review |

Look and feel are defined by root [DESIGN.md](../../DESIGN.md): tokens (section 3), app shell (section 4), page anatomy (section 5), components (section 6). Tokens live in `:root` of `global.css` (`--pr-*`); `app/theme.ts` mirrors them for antd and exports `chartColors`.

Shared primitives in `src/components/ui/`: `Page` (breadcrumbs, title row, actions), `StatCard` and `StatGrid`, `SectionCard` and `CardLink`, `StatusTag` and `statusTone`, `FilterBar` and `FilterField`, `Avatar`, `NameCell` and `LinkButton`, `DonutChart`, `ActivityList`, `KeyValueGrid`, `QueryState`, `MiniCalendar`, `PendingScreen`.

---

## 12. Accessibility and Responsive Notes

- `:focus-visible` draws a 2px primary outline (`global.css`).
- Navigation uses `aria-current="page"`, `aria-expanded` and labelled icon buttons; decorative icons are `aria-hidden`.
- The command palette uses listbox / option roles and `aria-selected`.
- Breakpoints in `global.css`: at 1280px `pr-with-rail` becomes one column; at 1080px the auth hero is hidden; at 900px the shell forces the collapsed sidebar and hides labels. There is no mobile drawer navigation.
- The sidebar toggle is hidden below 900px, and collapsed items rely on the `title` attribute for their name.

---

## 13. Gaps Against Target

1. Review the four wired shell screens against their mock prompts, and build `SystemHealthPage.tsx`, which is still a `PendingScreen`. (`main.tsx` already mounts `AppProviders`.)
2. Decide whether the top bar should keep polling the unread count every 60 s or receive pushes.
3. Add a not-found screen and an error boundary.
4. Add permission-aware navigation once `app/permissions.ts` has content.
5. Parse the API error envelope in `api/errors.ts` and show `request_id` in error states.
6. Remove or adopt the unused dependencies and the placeholder `app/router.tsx`.
7. Add `frontend/.env.example` documenting `VITE_API_BASE_URL`.
8. Replace client-side aggregation on the dashboard with a summary endpoint and add the mock's filters.
9. Add unit tests for `hashRouter.ts`, `CommandPalette.tsx`, `QueryState.tsx` and `api/client.ts`; there are no component tests. (`resolveActiveNav` and `resolvePage` are covered by `src/app/navigation.test.ts` and `src/app/routes.test.tsx`, which checks that every sidebar route and the id routes resolve; `utils/format.ts`, `compliance.ts` and `complianceLifecycle.ts` have unit tests.)

---

## Part B — Extended target specification (team-authored)

Part A above records what this batch must deliver in the house format and what exists in the code as of the
static review. Part B is the detailed target specification written by the team for this batch (commit
`8b665c51`, 2026-10-02). It is reproduced in full; only Markdown structure was restored (section headings,
lists and code blocks). Its section numbers are prefixed with `B.` to keep them distinct from Part A.

Where Part B describes a recommended structure, file layout or capability that differs from the code, treat it
as the target and use the as-built paths and status recorded in Part A.

### B.1 Purpose

This document defines the frontend implementation requirements for PR-001 — Foundation of PracROC.

PR-001 establishes the frontend architecture, application shell, routing, API client, state/query management, error handling, loading states, notifications, layout, security, accessibility, responsiveness, testing, build tooling, and development standards that all later PracROC frontend modules must follow.

This foundation must support later modules including:

- PR-002 — Authentication
- PR-003 — Tenancy
- PR-004 — Users & Access
- PR-005 — Client Management
- PR-006 — Entity Master
- PR-007 — Company Master
- PR-008 — LLP Master
- PR-009 — Directors / KMP
- PR-010 — Shareholders
- PR-011 — Auditors / Professionals
- PR-012 — Financial Year
- PR-013 — Documents
- PR-014 — Compliance Engine
- PR-015 — Calendar / Reminders
- PR-016 — Workflow / Tasks
- PR-017 — MCA Form Engine
- PR-018 — Form Validation
- PR-019 — Annual Filing
- PR-020 — Event-Based Filing
- PR-021 — Filing Register
- PR-022 — SRN / Challan
- PR-023 — DSC
- PR-024 — Meetings
- PR-025 — Resolutions / Minutes
- PR-026 — Statutory Registers
- PR-027 — Share Capital
- PR-028 — Share Certificates
- PR-029 — LLP Compliance
- Reports
- Settings
- Audit
- Integrations
- Notifications

### B.2 Frontend Goals

The frontend foundation must provide:

- stable application bootstrap
- modular architecture
- centralized routing
- reusable layout shell
- centralized API client
- query/data-fetching foundation
- authentication integration points
- tenancy integration points
- shared state conventions
- error boundaries
- standard loading states
- standard empty states
- standard error states
- shared form patterns
- shared notifications
- accessibility baseline
- responsive design baseline
- security baseline
- frontend observability hooks
- reusable design primitives
- testability
- production build readiness
- maintainable module boundaries

### B.3 Recommended Technology Baseline

Recommended frontend stack:

React

TypeScript

Vite

React Router

TanStack Query

Zustand or equivalent lightweight state store

Tailwind CSS or approved styling system

React Hook Form

Zod

Equivalent technologies are acceptable if they preserve the requirements in this specification.

### B.4 Frontend Project Structure

Recommended structure:

```text
frontend/
├── src/
│   ├── app/
│   │   ├── App.tsx
│   │   ├── providers/
│   │   ├── router/
│   │   ├── layout/
│   │   └── bootstrap/
│   ├── api/
│   │   ├── client.ts
│   │   ├── errors.ts
│   │   ├── types.ts
│   │   └── request-context.ts
│   ├── components/
│   │   ├── ui/
│   │   ├── feedback/
│   │   ├── forms/
│   │   ├── navigation/
│   │   └── layout/
│   ├── features/
│   ├── hooks/
│   ├── lib/
│   ├── state/
│   ├── types/
│   ├── utils/
│   ├── styles/
│   ├── assets/
│   └── main.tsx
├── public/
├── tests/
├── package.json
├── tsconfig.json
├── vite.config.ts
├── .env.example
└── README.md
```

Equivalent structures are acceptable if module boundaries remain clear.

### B.5 Application Bootstrap

The frontend must have a stable entry point.

Recommended:

```text
src/main.tsx
```

The entry point should only perform application bootstrap responsibilities.

Typical responsibilities:

- import global styles
- create React root
- mount application providers
- mount router
- initialize observability
- initialize runtime configuration if required

It should not contain feature-specific business logic.

### B.6 Root Application Component

Recommended:

```text
src/app/App.tsx
```

The root application should compose:

- global providers
- router
- error boundary
- query provider
- authentication provider hook
- tenant provider hook
- notification provider
- theme provider where applicable

### B.7 Provider Composition

Providers should be centralized.

Recommended conceptual hierarchy:

ErrorBoundary

```text
└── ThemeProvider
    └── QueryClientProvider
        └── AuthProvider
            └── TenantProvider
                └── NotificationProvider
                    └── RouterProvider
```

Exact order may vary depending on implementation needs.

### B.8 Provider Rules

- avoid duplicate providers in feature modules
- avoid circular provider dependencies
- keep provider responsibilities focused
- do not store all application state in one giant provider
- provider initialization must be deterministic
- provider teardown must be safe where relevant

### B.9 Routing Foundation

Routing must be centralized and extensible.

Recommended:

```text
src/app/router/
```

Route definitions must support:

- public routes
- protected routes
- tenant-aware routes
- nested layouts
- lazy-loaded feature modules
- error pages
- not-found page

### B.10 Route Structure

Recommended conceptual pattern:

```text
/
├── /login
├── /app
│   ├── /dashboard
│   ├── /clients
│   ├── /companies
│   ├── /documents
│   ├── /compliance
│   └── /settings
└── /404
```

Actual paths will evolve through later specs.

### B.11 Route Naming

Routes should:

- use lowercase
- use hyphens where needed
- avoid implementation-specific names
- remain stable after release
- avoid exposing sensitive identifiers unnecessarily

### B.12 Route Modules

Each major feature should own its route definitions.

Example:

```text
features/clients/routes.tsx
features/companies/routes.tsx
```

The root router should compose them.

### B.13 Lazy Loading

Large feature modules should support lazy loading.

Use route-level code splitting where useful.

Benefits:

- smaller initial bundle
- faster first load
- independent feature evolution

### B.14 Loading During Route Changes

Route-level lazy loading must show a controlled loading state.

Avoid:

- blank screens
- layout collapse
- uncontrolled flicker

### B.15 Not Found

Unknown routes must display a controlled 404/not-found page.

The page should provide:

- clear message
- navigation back to safe location
- no stack trace
- no developer details

### B.16 Route Error Handling

Route errors must be handled by a route-level error boundary or equivalent.

Do not allow route failures to blank the entire application.

### B.17 Protected Routes

PR-001 must provide a protected-route integration point for PR-002.

Protected routes must eventually support:

- unauthenticated redirect
- expired session handling
- loading while auth initializes
- access denied state
- return-to path where appropriate

### B.18 Tenant-Aware Routes

PR-001 must provide tenancy integration points for PR-003.

Tenant-aware navigation may eventually use:

- selected tenant context
- route segment
- header-derived context
- workspace-like context

The foundation must not assume a single permanent tenant.

### B.19 Application Shell

A reusable application shell must exist.

It should support:

- top header
- main sidebar
- secondary navigation
- breadcrumbs
- page title
- page actions
- page content
- drawers
- dialogs
- notifications
- contextual panels

### B.20 Application Shell Rules

The shell must:

- be responsive
- support collapsed navigation
- support future permission-aware navigation
- support tenant switching
- support user menu
- support notifications
- avoid feature-specific hard-coding

### B.21 Header Foundation

Header should support:

- product identity
- tenant selector
- search/command area if introduced
- notifications
- help/support
- user profile menu

Not all items must be active in PR-001, but layout should accommodate them.

### B.22 Sidebar Foundation

Sidebar should support:

- grouped navigation
- active state
- collapsed state
- permission filtering
- tenant-specific module availability
- nested sections
- responsive/mobile behavior

### B.23 Breadcrumb Foundation

Breadcrumbs should support:

Module → Section → Resource

Examples:

Clients → Client Details

Settings → Security

Share Capital → Share Certificates

### B.24 Page Header Pattern

Every major page should support:

- title
- optional subtitle
- breadcrumbs
- primary action
- secondary actions
- filters or contextual controls

### B.25 Shared UI Primitives

The foundation should provide reusable primitives for:

- Button
- Input
- Textarea
- Select
- Multi-select
- Checkbox
- Radio
- Switch
- Date input
- Date/time input
- Card
- Badge
- Alert
- Dialog
- Drawer
- Dropdown
- Tooltip
- Tabs
- Table
- Pagination
- Skeleton
- Spinner
- Empty state
- Error state
- Divider
- Avatar
- Breadcrumb
- Page header
- Status indicator

### B.26 UI Primitive Rules

Primitives must:

- use consistent spacing
- use consistent sizing
- expose disabled state
- expose loading state where relevant
- expose destructive state where relevant
- support keyboard use
- support focus states
- support accessible labels
- avoid duplicating styles feature-by-feature

### B.27 Design Tokens

The frontend should define shared design tokens for:

```text
spacing
```

font sizes

font weights

border radius

```text
shadows
breakpoints
z-index
```

status semantics

Colors may come from the existing PracROC design system.

### B.28 Theme Support

Theme architecture should allow:

- current default theme
- future dark mode if required
- consistent status colors
- centralized CSS variables or token system

Do not hard-code large amounts of visual styling throughout feature files.

### B.29 Styling Strategy

Use one consistent styling approach.

Possible:

Tailwind CSS

CSS Modules

design-system components

Avoid uncontrolled mixing of incompatible approaches.

### B.30 CSS Rules

- global CSS only for true global concerns
- feature styles remain scoped
- avoid excessive !important
- avoid arbitrary z-index values scattered across code
- avoid magic spacing values when token exists
- responsive behavior should use shared breakpoints

### B.31 Responsive Breakpoints

Responsive breakpoints should be centralized.

Common classes may represent:

```text
mobile
tablet
desktop
wide
```

Actual values must align with the chosen design system.

### B.32 Responsive Layout Baseline

The application must remain functional at:

- common laptop widths
- desktop widths
- tablet widths
- mobile widths if mobile support is included

### B.33 Responsive Sidebar

The sidebar should:

- remain persistent on desktop
- collapse where appropriate
- convert to drawer/sheet on smaller screens
- preserve active route
- remain keyboard accessible

### B.34 Responsive Tables

Tables must have a defined responsive strategy.

Options:

- horizontal scroll
- responsive columns
- card conversion
- condensed mode

Do not allow tables to break the page layout.

### B.35 Responsive Dialogs

Dialogs must:

- fit viewport
- allow vertical scrolling
- preserve close controls
- not overflow horizontally
- remain usable on smaller screens

### B.36 API Client Foundation

A centralized API client must exist.

Recommended:

```text
src/api/client.ts
```

All feature modules must use it.

### B.37 API Client Responsibilities

The client must support:

- configurable base URL
- JSON serialization
- request headers
- auth token injection
- tenant header injection
- request ID support
- timeout
- cancellation
- error normalization
- response parsing
- unauthorized handling
- retry coordination

### B.38 API Base URL

API base URL must come from environment/runtime configuration.

Example:

```text
VITE_API_BASE_URL=
```

Do not hard-code local development URLs throughout feature code.

### B.39 API Request Headers

The client should support:

Authorization

Content-Type

Accept

X-Request-ID

X-Tenant-ID

Idempotency-Key

where relevant.

### B.40 API Error Normalization

All backend errors should be normalized into a common frontend structure.

Recommended:

```text
type ApiError = {
  code: string
  message: string
  requestId?: string
  fieldErrors?: Array<{
    field: string
    code?: string
    message: string
  }>
  retryable?: boolean
}
```

### B.41 Unknown API Errors

Unexpected errors must map to a safe fallback.

Example:

Something went wrong. Please try again.

Do not expose raw stack traces or internal server details.

### B.42 Network Errors

Network errors should be distinguishable from:

- validation errors
- permission errors
- not-found errors
- server errors

### B.43 API Request Cancellation

Support cancellation using:

AbortController

or equivalent.

Cancel requests where useful when:

- route changes
- search term changes rapidly
- tenant switches
- user logs out

### B.44 API Timeout

Frontend API client should support configurable request timeout.

No request should hang indefinitely.

### B.45 Unauthorized Response Handling

On 401:

- session state should be invalidated appropriately
- protected data cache should be cleared where required
- user may be redirected to login
- return path may be preserved where safe

### B.46 Forbidden Response Handling

On 403:

- do not automatically log user out
- show access denied
- avoid leaking protected resource details

### B.47 Not Found Response Handling

On 404:

- show resource-not-found state
- preserve application shell where appropriate
- avoid generic crash behavior

### B.48 Conflict Handling

On 409:

- show meaningful conflict feedback
- support stale-data conflict patterns
- support duplicate-resource messages
- support idempotency conflict messages

### B.49 Rate Limit Handling

On 429:

- show temporary throttling state
- respect Retry-After when available
- avoid aggressive automatic retry loops

### B.50 Query/Data Fetching Foundation

Recommended:

TanStack Query

or equivalent.

The query layer should manage:

- remote data cache
- loading state
- error state
- retries
- invalidation
- background refresh
- mutation state

### B.51 Query Client

Create one application-level query client.

Avoid creating a new query client inside each feature.

### B.52 Query Keys

Use structured query keys.

Recommended:

["tenant", tenantId, "clients", filters]

["tenant", tenantId, "company", companyId]

### B.53 Query Key Factory

A query key factory or convention should exist.

This prevents:

- key collisions
- inconsistent invalidation
- cross-tenant cache leakage

### B.54 Tenant Cache Isolation

Tenant-specific query keys must include tenant identity.

Tenant switching must never display previous tenant data.

### B.55 User Cache Isolation

Sensitive user-specific queries should include relevant identity/session context where needed.

Logout must clear protected cached data.

### B.56 Query Retry Rules

Retry should be deliberate.

Do not automatically retry:

- 400 validation errors
- 401 authentication errors
- 403 authorization errors
- 404 resource-not-found errors

Temporary server/network errors may be retried with bounded limits.

### B.57 Stale Time

Stale times should be selected per data type.

Examples:

- static reference data may stay fresh longer
- compliance status may refresh more often
- active job status may refresh frequently

Do not use one arbitrary stale time globally for all data.

### B.58 Mutation Rules

Mutations should:

- expose loading state
- prevent accidental duplicate submission where required
- invalidate relevant queries
- update cache carefully
- handle rollback for optimistic updates
- show success/failure feedback

### B.59 Optimistic Updates

Use optimistic updates only when:

- rollback is reliable
- conflict risk is low
- user experience benefit is clear

Avoid optimistic behavior for legally significant or irreversible operations.

### B.60 Local State

Use local React state for local UI concerns.

Examples:

- dialog open state
- selected tab
- temporary filters
- local form controls

Do not put every value in global state.

### B.61 Global State

Use global state only for cross-cutting concerns.

Potential examples:

- authentication state
- tenant selection
- UI shell state
- feature flags
- user preferences

### B.62 Global Store

If using Zustand or equivalent:

- stores must be focused
- avoid one giant global store
- avoid storing server cache data that belongs in query layer
- reset sensitive state on logout
- reset/isolate tenant state on tenant switch

### B.63 Authentication State Integration

PR-001 must provide integration points for PR-002.

Auth state should eventually support:

```text
initializing
authenticated
unauthenticated
expired
```

### B.64 Tenant State Integration

PR-001 must provide integration points for PR-003.

Tenant state should eventually support:

- available tenants
- active tenant
- switching tenant
- initializing tenant
- tenant access failure

### B.65 Tenant Switching

Tenant switch must coordinate:

cancel in-flight requests

clear tenant-specific cache

update tenant state

load tenant configuration

load tenant permissions

refresh navigation

load target tenant data

The foundation must allow this sequence.

### B.66 Race Conditions

The frontend must avoid race conditions during:

- login
- logout
- tenant switch
- rapid route changes
- rapid search
- concurrent mutations

### B.67 Request Staleness

Old responses must not overwrite newer state after:

- tenant change
- route change
- filter change
- logout

Cancellation or request-context checks should prevent this.

### B.68 Form Foundation

Recommended:

React Hook Form

Zod

or equivalent.

### B.69 Form Responsibilities

Forms should support:

- default values
- controlled validation
- field errors
- form errors
- server errors
- dirty state
- submit state
- reset
- cancellation
- nested fields
- arrays where required

### B.70 Form Validation

Client validation improves UX but backend remains authoritative.

Frontend validation must not replace server validation.

### B.71 Server Field Errors

Backend field errors should map to matching form fields.

Example:

email → "Email already exists"

### B.72 Form Submission

While submitting:

- disable duplicate primary submission
- show loading indicator
- preserve entered data on failure
- avoid duplicate API calls

### B.73 Unsaved Changes

Long or complex forms should support unsaved-change protection where appropriate.

Do not prompt for trivial changes unnecessarily.

### B.74 Destructive Actions

Destructive actions should use confirmation.

Examples:

- delete
- archive where significant
- revoke
- deactivate
- cancel filing
- remove user access

### B.75 Destructive Confirmation

Confirmation should include:

- clear action
- affected resource
- consequences
- explicit destructive button

Avoid vague "Are you sure?" for high-impact operations.

### B.76 Loading State Foundation

Provide standard loading states for:

- page load
- table load
- card load
- button action
- route load
- modal load

### B.77 Loading State Rules

- use skeletons for structured content where useful
- use spinner for short indeterminate actions
- do not block entire application unnecessarily
- ensure loading indicator is accessible
- prevent repeated submit where needed

### B.78 Empty State Foundation

Provide standard empty states for:

no records

no search results

no filtered results

not configured

no access

### B.79 Empty State Content

Good empty states should include:

- concise reason
- helpful next action
- context-appropriate icon/visual if design system supports it

### B.80 Error State Foundation

Provide standard states for:

generic error

network error

access denied

not found

service unavailable

dependency unavailable

### B.81 Error State Actions

Possible actions:

- retry
- go back
- refresh
- contact admin
- change tenant
- return to dashboard

depending on error type.

### B.82 Error Boundary

A global error boundary must exist.

It should:

- capture unexpected render errors
- render controlled fallback
- support retry/reload
- report error to monitoring when enabled
- avoid exposing stack trace

### B.83 Feature-Level Error Boundaries

Large independent features may have their own boundary.

This prevents one feature failure from taking down the entire shell.

### B.84 Notification Foundation

A centralized notification/toast system should exist.

Support:

```text
success
info
warning
error
```

### B.85 Notification Rules

- use notifications for transient feedback
- do not use toast as sole display of form validation
- avoid duplicate repeated notifications
- allow sufficient display time
- support accessible announcement

### B.86 Persistent Alerts

Use persistent inline alerts for:

- blocking compliance issues
- access problems
- service outages
- validation requiring user action
- form-level failure

### B.87 Accessibility Baseline

The application must follow an accessibility baseline aligned with WCAG principles.

Core requirements:

- keyboard navigation
- visible focus
- semantic HTML
- accessible labels
- sufficient contrast
- proper heading hierarchy
- dialog focus management
- screen-reader-friendly status changes

### B.88 Keyboard Navigation

All major interactive controls must be keyboard usable.

This includes:

- buttons
- links
- tabs
- menus
- dialogs
- drawers
- form controls
- table actions

### B.89 Focus Management

On dialog open:

- focus should move inside dialog

On dialog close:

- focus should return to triggering control where possible

### B.90 Skip Navigation

Large application shells should consider a "skip to content" mechanism.

### B.91 Icon Accessibility

Icon-only buttons must have:

```text
aria-label
```

or equivalent accessible name.

Decorative icons should be hidden from screen readers where appropriate.

### B.92 Color Semantics

Color must not be the only way to communicate:

- success
- failure
- warning
- selected state
- overdue state

Use text/icon/shape as additional indicator.

### B.93 Table Accessibility

Tables should:

- use semantic table structure where applicable
- identify headers
- expose sortable columns accessibly
- support keyboard actions
- provide accessible action labels

### B.94 Form Accessibility

Forms should:

- associate labels with fields
- mark required fields
- associate error text with fields
- provide meaningful validation messages
- avoid placeholder-only labels

### B.95 Responsive Accessibility

Mobile/responsive transformations must not remove keyboard or screen-reader access.

### B.96 Frontend Security

The frontend must never be treated as the final security boundary.

Server authorization remains authoritative.

### B.97 Token Handling

Authentication token strategy belongs to PR-002, but frontend must support safe handling.

Requirements:

- do not expose tokens in URLs
- do not log tokens
- do not include tokens in analytics
- clear tokens/session state on logout
- avoid unnecessary persistence

### B.98 Browser Storage

Any use of:

localStorage

sessionStorage

IndexedDB

```text
cookies
```

must be documented.

Sensitive values should not be persisted unless required.

### B.99 XSS Safety

Avoid:

dangerouslySetInnerHTML

unless content is sanitized and usage is reviewed.

User-generated HTML must never be trusted directly.

### B.100 URL Safety

User-controlled URLs should be validated.

Prevent:

javascript:

data:

navigation where unsafe.

### B.101 File Download Safety

File downloads should:

- come from authorized backend endpoint or trusted signed URL
- use safe filename
- not expose credentials
- handle expired links gracefully

### B.102 CSRF Readiness

If future authentication uses cookies:

- CSRF token support must be possible
- mutating requests must support CSRF header/token
- same-site cookie behavior must be compatible

### B.103 Clickjacking

Frontend deployment should support frame restrictions via security headers.

### B.104 Content Security Policy

Frontend architecture should remain compatible with a strict CSP.

Avoid unnecessary inline scripts and unsafe eval patterns.

### B.105 Environment Variables

Frontend environment variables must be treated as public build/runtime configuration.

Never place secrets in:

VITE_*

variables.

### B.106 Frontend .env.example

Recommended:

```text
VITE_APP_NAME=
VITE_API_BASE_URL=
VITE_APP_ENV=
VITE_ENABLE_DEBUG=
```

Only non-secret values should be present.

### B.107 Runtime Configuration

If deployment requires changing API URL without rebuilding, support a runtime config mechanism.

Example:

```text
/config.json
```

or server-injected environment config.

### B.108 Feature Flags

Frontend feature flags may control visibility.

Server must still enforce permissions.

Feature flags must not become authorization.

### B.109 Permission-Aware UI

Future PR-004 should be able to hide/disable actions based on permissions.

The foundation should support:

```text
can("clients.create")
can("settings.manage")
```

or equivalent.

### B.110 Hidden Actions

Hiding an action in frontend does not replace backend authorization.

### B.111 Navigation Permission Filtering

Navigation should eventually support permission-based visibility.

Unauthorized routes must still be protected server-side.

### B.112 Tenant-Specific Navigation

PR-003 should be able to enable/disable navigation based on active tenant/module configuration.

### B.113 Status Components

Provide consistent status badges/indicators.

Examples:

```text
active
inactive
pending
completed
failed
draft
submitted
approved
rejected
```

Exact values are module-specific.

### B.114 Date Formatting

Use centralized date formatting utilities.

Do not manually format dates differently across modules.

### B.115 Timezone Formatting

Display timestamps according to configured/user timezone.

Do not assume browser timezone is always authoritative.

### B.116 Number Formatting

Use centralized number formatting.

Support:

- integers
- decimals
- percentages
- currency

### B.117 Currency Formatting

Currency display should use:

Intl.NumberFormat

or equivalent.

Currency code should come from data/configuration.

### B.118 File Size Formatting

Use reusable file-size formatting.

Example:

KB

MB

GB

### B.119 Search Inputs

Search fields should:

- debounce where appropriate
- cancel stale requests
- preserve current filters
- show no-results state
- remain keyboard accessible

### B.120 Filter Foundation

Shared filter components should support:

- text
- select
- multi-select
- date range
- status
- tenant-specific filters
- clear/reset

### B.121 Filter State

Filter state should be predictable.

Where useful, filters should be reflected in URL query parameters.

Benefits:

- shareable URLs
- browser back/forward
- refresh persistence

### B.122 Pagination UI

Pagination component should support:

- current page
- page size
- total results
- next/previous
- disabled state
- loading state

### B.123 Sorting UI

Sortable tables should:

- show active sort
- support ascending/descending
- remain keyboard accessible
- map to API sorting convention

### B.124 Table Foundation

Shared table should support:

- loading
- empty
- error
- sorting
- filtering hooks
- row actions
- pagination
- selection where required
- responsive behavior

### B.125 Row Actions

Row actions should be predictable.

Examples:

View

Edit

Archive

Delete

More

Destructive actions should require clear confirmation.

### B.126 Bulk Selection

If bulk actions are supported:

- selected count must be visible
- clear selection must be possible
- action eligibility must be validated
- server must authorize every affected record

### B.127 Modal Foundation

Shared modal should support:

- title
- description
- body
- footer
- primary action
- cancel action
- loading state
- focus trap
- escape behavior

### B.128 Drawer Foundation

Drawers should support:

- detail preview
- edit forms
- contextual actions
- responsive behavior
- keyboard close

### B.129 Tabs

Tabs should:

- have semantic role
- support keyboard navigation
- preserve active state as appropriate
- avoid hiding critical validation unintentionally

### B.130 Breadcrumbs

Breadcrumb items should:

- reflect current hierarchy
- allow navigation where appropriate
- avoid exposing internal IDs unnecessarily
- use human-readable labels

### B.131 Page Titles

Browser page title should update by route.

Example:

Clients | PracROC

### B.132 Document Metadata

Set useful metadata:

- page title
- application name
- favicon
- description

Public SEO is not the primary concern for authenticated application screens.

### B.133 Performance Foundation

Frontend should avoid:

- huge initial bundles
- unnecessary global re-renders
- repeated identical API requests
- excessive polling
- rendering thousands of rows without virtualization/pagination

### B.134 Code Splitting

Large features should be lazy-loaded.

Shared dependencies should not be duplicated across chunks unnecessarily.

### B.135 Memoization

Use memoization where profiling indicates value.

Avoid premature blanket use of useMemo/useCallback.

### B.136 Virtualization

Large data grids may use row virtualization when pagination alone is insufficient.

### B.137 Image Assets

Use optimized images.

Avoid shipping oversized raw assets.

### B.138 Icons

Use one consistent icon set where possible.

Avoid mixing many icon libraries.

### B.139 Bundle Analysis

Production workflow should allow bundle analysis if size becomes problematic.

### B.140 Observability

Frontend should support integration with:

- error monitoring
- performance monitoring
- structured client diagnostics

### B.141 Frontend Error Monitoring

Unhandled errors may be sent to an approved monitoring service.

Do not include:

- auth tokens
- passwords
- sensitive form fields
- document contents

### B.142 Request Correlation

Where backend returns X-Request-ID, frontend error details may display or log the request ID for support.

### B.143 User-Facing Request ID

For support-friendly errors, UI may show:

Reference ID: <request_id>

where useful.

### B.144 Analytics

If product analytics is introduced later:

- sensitive user data must not be included unnecessarily
- auth tokens must never be included
- regulatory document content must not be included
- consent/policy requirements must be followed

### B.145 Logging

Frontend console logging must be controlled.

Production should avoid verbose debug logging.

Never log secrets.

### B.146 Debug Mode

Development may support debug tools.

Production must disable:

- verbose diagnostics
- mocked authentication
- fake data bypasses
- internal debug panels unless explicitly protected

### B.147 Mock Data

Mock data may be used during frontend development.

Rules:

- clearly separated from production paths
- production build must not silently fall back to mocks
- mock mode must be explicit
- fake data must not look like real customer data unnecessarily

### B.148 API Mocking

Use mock service layers/testing tools rather than scattering if demo conditions in feature code.

### B.149 Testing Strategy

Frontend tests should include:

```text
unit
component
integration
route
accessibility
```

security-sensitive behavior

### B.150 Unit Tests

Unit tests should cover:

- utilities
- formatters
- validators
- query-key factories
- permission helpers
- state reducers/selectors

### B.151 Component Tests

Component tests should cover:

- loading state
- empty state
- error state
- disabled state
- keyboard interaction
- form validation

### B.152 Application Shell Test

At minimum:

- shell renders
- router mounts
- provider tree mounts
- no fatal runtime error

### B.153 Route Tests

Test:

- known route
- unknown route
- protected route placeholder behavior
- nested layout
- error route

### B.154 API Client Tests

Test:

- base URL
- JSON parsing
- standardized error parsing
- unauthorized handling
- request cancellation
- tenant header injection
- request ID behavior

### B.155 Query Cache Tests

Test:

- query key isolation
- tenant switching
- logout cache clear
- invalidation after mutation

### B.156 Form Tests

Test:

- required fields
- invalid values
- server errors
- successful submit
- duplicate submit prevention
- preserved data after failure

### B.157 Accessibility Tests

Automated checks should be used where practical.

Also manually verify:

- keyboard navigation
- focus behavior
- dialog focus
- form labels
- icon labels
- status semantics

### B.158 Responsive Tests

Test at representative widths.

At minimum:

- desktop
- laptop
- tablet
- mobile if supported

### B.159 Test Framework

Recommended:

Vitest

React Testing Library

Optional:

Playwright

for end-to-end coverage.

### B.160 End-to-End Testing Readiness

The foundation should support E2E tests for later modules.

Initial E2E smoke may cover:

load app

navigate route

backend connectivity

error page

### B.161 TypeScript

TypeScript is mandatory for core frontend code.

### B.162 TypeScript Strictness

Recommended:

```text
{
  "strict": true
}
```

or a staged equivalent with documented exceptions.

### B.163 Avoid any

Use unknown and type narrowing instead of broad any.

If any is unavoidable, keep usage local and documented.

### B.164 Type Sharing

Frontend API types should be generated or centrally defined.

Do not redefine the same DTO shape in many features.

### B.165 Runtime Validation

TypeScript types do not validate network data.

Use runtime validation where untrusted/external response safety requires it.

### B.166 Linting

Use ESLint or equivalent.

Rules should detect:

- unused imports
- hook misuse
- unsafe patterns
- unreachable code
- common TypeScript issues

### B.167 Formatting

Use Prettier or equivalent.

Formatting should be automated and consistent.

### B.168 Required Frontend Verification

Run:

```text
npx tsc --noEmit
```

This must pass.

### B.169 Frontend Lint Verification

Run repository-equivalent command, for example:

```text
npm run lint
```

This must pass.

### B.170 Frontend Test Verification

Run repository-equivalent command, for example:

```text
npm test
```

or:

```text
npm run test
```

Required foundation tests must pass.

### B.171 Frontend Build Verification

Run repository-equivalent production build command:

```text
npm run build
```

or package-manager equivalent.

This must pass.

### B.172 Dependency Management

Use one package manager consistently.

Possible:

```text
pnpm
npm
yarn
```

Do not maintain conflicting lockfiles without reason.

### B.173 Package Lock

Lockfile must be committed.

This ensures reproducible dependency resolution.

### B.174 Dependency Review

Remove:

- unused packages
- duplicate libraries serving same purpose
- abandoned packages where alternatives are available

### B.175 Dependency Security

Review frontend dependencies for known vulnerabilities.

Critical vulnerabilities must be addressed before production release.

### B.176 Build Tool

Recommended:

Vite

Configuration should support:

- development
- test
- production
- environment variables
- aliases
- code splitting

### B.177 Import Aliases

Recommended aliases:

```text
@/app
@/api
@/components
@/features
@/hooks
@/lib
@/state
@/types
```

Aliases must be aligned between:

- tsconfig
- Vite
- tests

### B.178 Circular Imports

Avoid circular imports.

Feature modules should not import deep internals from unrelated modules.

### B.179 Barrel Files

Use barrel exports carefully.

Do not create circular dependencies through broad index.ts files.

### B.180 Feature Module Pattern

Recommended:

```text
features/<feature>/
├── api/
├── components/
├── hooks/
├── pages/
├── routes/
├── schemas/
├── state/
├── types/
└── utils/
```

Only include directories actually needed.

### B.181 Feature Encapsulation

A feature should expose a clear public interface.

Avoid importing deeply into:

```text
features/other-feature/internal/...
```

### B.182 Shared vs Feature Code

Code belongs in shared folders only if multiple features genuinely use it.

Do not prematurely generalize feature-specific components.

### B.183 Utility Organization

Avoid one giant:

```text
utils.ts
```

Prefer focused utilities:

```text
date.ts
currency.ts
files.ts
strings.ts
validation.ts
```

### B.184 Constants

Feature-specific constants belong with the feature.

Global constants should be limited to true application-wide values.

### B.185 Status Enums

Use typed status values.

Example:

```text
type Status = "active" | "inactive"
```

or generated API enums.

Avoid free-form status strings scattered across code.

### B.186 API DTOs

Request and response DTO types should reflect backend contract exactly.

Do not mix display/view-model fields into API DTOs without clear conversion.

### B.187 View Models

Complex screens may use view models derived from API data.

This keeps formatting and presentation logic out of transport types.

### B.188 Dates in Frontend State

Keep API date strings intact until conversion is needed.

Avoid ambiguous JavaScript Date conversions for date-only values.

### B.189 Date-Only Values

A date such as:

2026-10-02

must not accidentally shift timezone during rendering.

### B.190 Accessibility Component Review

Every shared component should be reviewed for:

- semantic role
- keyboard behavior
- focus
- labeling
- error state
- disabled state

### B.191 Modal Stacking

Centralize z-index layering for:

- header
- sidebar
- dropdown
- tooltip
- modal
- toast

Avoid arbitrary stacking conflicts.

### B.192 Scroll Management

Route changes should handle scroll position intentionally.

Dialogs/drawers should prevent background scroll where appropriate.

### B.193 Body Overflow

Modal open/close must restore body scrolling correctly.

### B.194 Mobile Touch Targets

Buttons and touch controls should have sufficiently large hit areas.

### B.195 Loading Skeleton Layout

Skeletons should roughly match final content dimensions to reduce layout shift.

### B.196 Layout Shift

Avoid unnecessary cumulative layout shift from:

- late image dimensions
- changing nav sizes
- missing placeholders

### B.197 Empty State Actions

Empty-state primary actions must respect permissions.

Do not show "Create" action to users who cannot create.

### B.198 Permission State

When permission data is loading, avoid briefly showing unauthorized controls.

### B.199 Auth Initialization

Do not flash protected application content before auth state is known.

### B.200 Tenant Initialization

Do not fetch tenant-specific resources before tenant context is resolved.

### B.201 Tenant Switch Loading

During tenant switch:

- display controlled transition
- disable duplicate switching
- cancel old tenant requests
- clear old tenant state
- load new tenant context

### B.202 Logout Cleanup

Logout must clear:

- auth state
- tenant state where appropriate
- protected query cache
- sensitive global stores
- pending protected requests

### B.203 Session Expiry

On session expiry:

- avoid infinite redirect loops
- clear stale auth state
- preserve safe return path if appropriate
- show login/session-expired UX

### B.204 Offline Handling

The foundation should distinguish:

- browser offline
- backend unavailable
- request timeout

Offline-first support is not mandatory unless separately specified.

### B.205 Reconnection

When connectivity returns, stale queries may refresh according to query policy.

Avoid uncontrolled mutation retries.

### B.206 Polling

Polling must be used sparingly.

Good candidates:

- background job status
- system health
- processing progress

Poll intervals must stop when screen unmounts or job completes.

### B.207 Realtime Readiness

Architecture should remain compatible with future:

- WebSocket
- Server-Sent Events

Realtime integration must respect:

- auth
- tenant context
- cache invalidation
- reconnect behavior

### B.208 Realtime Event Handling

Future realtime events should update query cache rather than create parallel unmanaged state.

### B.209 Localization Readiness

Even if initial UI is English-only, avoid embedding business logic into display strings.

Use centralized labels where practical.

### B.210 Timezone Readiness

User/tenant timezone should be available to formatters.

### B.211 Locale Formatting

Use browser/platform internationalization APIs where appropriate.

### B.212 Print Views

Certain later modules may require print-friendly views.

Foundation CSS should not make print styling impossible.

### B.213 PDF Preview Readiness

Document modules may require embedded PDF preview.

Layout should support large document preview panels.

### B.214 File Upload UI

Shared file upload should support:

- drag/drop if desired
- file picker
- size validation
- type validation
- progress
- error
- remove/retry
- accessible label

### B.215 File Upload Security UX

Client-side validation is convenience only.

Backend must validate again.

### B.216 File Download UX

Downloads should show:

- filename
- loading/progress where possible
- failure message
- expired-link handling

### B.217 Search Command Foundation

If command palette/global search is introduced later, architecture should support:

- keyboard shortcut
- permission-aware results
- tenant-aware results
- grouped search results

### B.218 Command Palette Security

Global search must not surface unauthorized resources.

### B.219 Notification Center Readiness

Layout should support a future persistent notification center.

### B.220 Settings Navigation Readiness

Foundation should support large settings areas with:

- top-level sections
- nested navigation
- breadcrumbs
- stable active states

### B.221 Reports Readiness

Foundation should support:

- filter-heavy screens
- charts
- tables
- exports
- saved reports
- scheduled reports

### B.222 Charting

Use one consistent chart library if charts are introduced.

Charts must:

- have accessible labels
- not rely only on color
- render responsively

### B.223 Dense Data Screens

PracROC contains enterprise data-heavy workflows.

The design system must support:

- dense tables
- compact filters
- summary cards
- side panels
- batch actions

without sacrificing readability.

### B.224 Long Forms

Enterprise forms should support logical sections.

Use:

- tabs
- accordions
- steps
- grouped cards

where appropriate.

### B.225 Wizard Foundation

Future filing/onboarding flows may require multi-step wizards.

Foundation should support:

- current step
- completed steps
- validation per step
- back/next
- save draft
- resume

### B.226 Draft State

Draft data persistence strategy belongs to each feature.

Frontend must not assume drafts live only in local browser storage.

### B.227 Conflict UX

When server rejects stale update:

- explain conflict
- offer reload/refresh
- avoid silently overwriting another user's changes

### B.228 Multi-User Editing Readiness

Foundation should remain compatible with later concurrency indicators and version conflicts.

### B.229 Error Reference

Support users may need a request/error reference.

The UI should be able to display backend request ID on technical failures.

### B.230 Maintenance Mode UX

If backend is in maintenance mode:

- show controlled maintenance screen/banner
- do not show generic crash
- allow retry

### B.231 Degraded Service UX

If optional service is degraded:

- show targeted warning
- keep unaffected modules usable

### B.232 Feature Unavailable UX

Feature flags/modules disabled for tenant should show either:

- no navigation
- controlled unavailable page

not a broken screen.

### B.233 Permission Denied UX

Access denied page should:

- clearly state lack of access
- avoid exposing protected details
- provide safe navigation

### B.234 Browser Support

Supported browsers should be documented.

Recommended modern baseline:

- recent Chrome
- recent Edge
- recent Firefox
- recent Safari where required

### B.235 Legacy Browser Support

Do not add heavy compatibility layers for unsupported legacy browsers without requirement.

### B.236 Production Source Maps

Source map strategy must be explicit.

If source maps are generated:

- do not expose them publicly unintentionally
- allow secure upload to error-monitoring service

### B.237 CSP Compatibility

Avoid frontend dependencies requiring unsafe eval if possible.

### B.238 Service Worker

Do not introduce service worker/PWA caching unless explicitly required.

Incorrect caching can create stale enterprise data.

### B.239 Browser Cache

Authenticated API responses should not rely on browser caching for sensitive data unless backend explicitly permits it.

### B.240 Static Asset Caching

Hashed static assets may be cached aggressively.

### B.241 Build Output

Production output should be deterministic and deployable.

No environment secrets should be embedded.

### B.242 CI Frontend Checks

CI must run at least:

dependency install

```text
lint
```

TypeScript check

```text
tests
```

production build

where tests are configured.

### B.243 Required Type Check

Mandatory:

```text
npx tsc --noEmit
```

must pass.

### B.244 Corruption Check

After generated-code batches, verify frontend source does not contain:

- malformed URLs
- accidental lines beginning with /api/
- corrupted //
- malformed imports
- broken TS/TSX strings
- unresolved placeholder tokens
- PowerShell interpolation artifacts

### B.245 PowerShell Generation Safety

If frontend source is generated through PowerShell:

Use only literal single-quoted here-strings for source code:

@'

...

'@

The closing:

'@

must begin at column 0.

Do not use expandable here-strings for TypeScript/TSX source code.

### B.246 Safe Patching

When patching existing files such as:

```text
App.tsx
router.tsx
main.tsx
```

patches must:

- use literal markers
- be idempotent
- fail when expected marker is missing
- avoid regex unless necessary
- use [regex]::Escape(...) when matching literal text through regex
- avoid accidental $1/$ interpolation

### B.247 Verification Before Success

A batch must not report success until:

```text
npx tsc --noEmit
```

passes.

Where configured:

```text
npm run lint
npm test
npm run build
```

must also pass.

### B.248 Frontend Documentation

Document:

- project structure
- install command
- dev command
- environment variables
- type-check command
- lint command
- test command
- build command
- route structure
- API client usage
- query conventions
- state conventions
- component conventions

### B.249 Storybook / Component Catalog

A component catalog is optional.

If introduced, it may document shared primitives and states.

It must not become a requirement for production runtime.

### B.250 Developer Experience

The frontend should support fast local development with:

- clear scripts
- predictable aliases
- stable types
- useful linting
- fast reload
- deterministic environment config

### B.251 Frontend Acceptance Checklist

- [ ] Frontend project structure exists.
- [ ] TypeScript is configured.
- [ ] Vite/build tooling is configured.
- [ ] Root entry point exists.
- [ ] App component exists.
- [ ] Provider composition is centralized.
- [ ] Router is centralized.
- [ ] 404 route exists.
- [ ] Route error state exists.
- [ ] Application shell exists.
- [ ] Header foundation exists.
- [ ] Sidebar foundation exists.
- [ ] Breadcrumb foundation exists.
- [ ] Shared UI primitives exist.
- [ ] API client exists.
- [ ] API base URL is configurable.
- [ ] API errors are normalized.
- [ ] Request cancellation is supported.
- [ ] Query client exists.
- [ ] Query-key convention exists.
- [ ] Tenant cache isolation is supported.
- [ ] Logout cache clear is supported.
- [ ] Global state strategy is defined.
- [ ] Auth integration point exists.
- [ ] Tenant integration point exists.
- [ ] Forms have shared patterns.
- [ ] Loading states exist.
- [ ] Empty states exist.
- [ ] Error states exist.
- [ ] Notification system exists.
- [ ] Error boundary exists.
- [ ] Responsive baseline is implemented.
- [ ] Accessibility baseline is implemented.
- [ ] Frontend security baseline is implemented.
- [ ] Frontend environment contains no secrets.
- [ ] TypeScript check passes.
- [ ] Lint passes.
- [ ] Tests pass where configured.
- [ ] Production build passes.
- [ ] Corruption checks pass.
- [ ] Production mock/debug bypasses are disabled.

### B.252 Required Frontend Tests

At minimum:

- [ ] application shell renders
- [ ] provider tree mounts
- [ ] router mounts
- [ ] unknown route renders 404
- [ ] global error boundary renders fallback
- [ ] API client normalizes errors
- [ ] request cancellation works
- [ ] query key isolation works
- [ ] logout clears protected cache
- [ ] tenant switch isolation pattern works once tenancy is implemented
- [ ] form validation works
- [ ] button loading/disabled state works
- [ ] keyboard access works for shared controls
- [ ] modal focus behavior works

### B.253 Required Verification Commands

Run:

```text
npx tsc --noEmit
```

Result:

- [ ] Pass

Run repository-equivalent lint:

```text
npm run lint
```

Result:

- [ ] Pass

Run repository-equivalent tests:

```text
npm test
```

or:

```text
npm run test
```

Result:

- [ ] Pass or documented N/A if test framework is not yet introduced

Run production build:

```text
npm run build
```

Result:

- [ ] Pass

### B.254 Negative Acceptance Conditions

The frontend foundation must not be marked complete if any of the following remain:

- frontend cannot start
- application shell crashes
- TypeScript errors remain
- production build fails
- routing is not centralized
- unknown routes blank the screen
- API calls are duplicated across ad-hoc clients
- auth/session state can leak across users
- tenant-specific cache can leak across tenants
- tokens appear in logs or URLs
- frontend contains production secrets
- global error boundary is missing
- critical loading/error/empty states are missing
- core controls are not keyboard accessible
- layout breaks at supported responsive widths
- production build silently uses mock authentication
- source code contains generation corruption
- required verification commands fail

### B.255 Definition of Done

PR-001 — Foundation — FRONTEND is considered complete only when:

1. The frontend has a stable React/TypeScript application bootstrap.
2. Routing is modular, extensible, and provides controlled 404/error handling.
3. A reusable application shell exists for all future PracROC modules.
4. Shared UI primitives and enterprise data-screen patterns are established.
5. A centralized API client handles configuration, auth integration, tenant integration, request IDs, cancellation, timeouts, and standardized errors.
6. Query/data management is centralized with correct cache isolation.
7. Authentication and tenancy can be integrated by PR-002 and PR-003 without architectural redesign.
8. Shared form, loading, empty, error, notification, and destructive-action patterns exist.
9. Accessibility and responsive baselines are implemented.
10. Frontend security prevents token leakage, unsafe HTML use, accidental secret bundling, and stale protected state across sessions/tenants.
11. TypeScript, linting, testing, and production build tooling are configured.
12. npx tsc --noEmit passes.
13. Production build passes.
14. Required foundation tests pass.
15. Corruption checks pass after generated-code batches.
16. No critical architecture, security, accessibility, responsive, or build blocker remains.
17. Future PracROC modules can be implemented consistently on top of this frontend foundation.
