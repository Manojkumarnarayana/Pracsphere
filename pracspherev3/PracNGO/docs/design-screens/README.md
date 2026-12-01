# PracNGO screens

All screens follow `pracappsdesign/DESIGN.md`: `AppShell` (navy sidebar, pracROC top bar, app grid), `PageContainer`,
`PageHeader`, `StatGrid` / `StatCard`, `SectionCard`, `KeyValueGrid`, `StatusTag` (tones only, no raw colours),
`EmptyState` / `NoResultsState` / `ErrorState` / `LoadingState` / `QueryState`, antd themed tables and forms. Archetypes
from DESIGN.md section 7: H hub, L list, W workspace.

| Screen | Route | Type | Contents |
|---|---|---|---|
| Overview | `/` | H | Six stat cards (entities, renewals due, overdue/expired, open checklists, open projects, UCs awaiting approval) and the next 90 days of deadlines with source and "unverified" tag |
| Entities | `/entities` | L | Search and kind filter, table (name, kind, state, masked PAN, registrations, renewal state); primary action "New entity" (party picked from PracHub) |
| Entity | `/entities/:id` | W | Header with kind tag; tabs: Profile (facts, trustees / governing body), Registrations (renew-by with citation tooltip, standing), Donations and 10BD (bank accounts, donors with masked IDs, donations by FY, 10BD export for managers), FCRA (summary, admin share, quarterly receipts, utilisation), Projects and UCs (expandable rows with UC prepare / approve, portal switch), Checklists (progress "n / total done", new checklist), Client portal (share switch) |
| Registrations | `/registrations` | L | Stat cards by standing (link to filtered list), standing filter, cross-entity table |
| Checklists | `/work` | L | Status filter and search; progress tag per checklist |
| Checklist | `/work/:id` | W | Summary grid; "Steps" card with "n / total done"; each step openable in any order, done = green tick and green row, not applicable shown with reason, locked step shows its reason (maker-checker or evidence); due date per filing with engine/local and unverified tag; evidence modal for reference / document steps |
| Deadlines | `/deadlines` | L | Window selector (30-365 days), renewals and filings with due level and source |
| Audit log | `/admin/audit-log` | L | Admin only; action filter |

Empty and error states use the shared components; every status is a labelled `StatusTag`. Statutory dates always carry an
"unverified" tag or warning alert.

## Account menu screens (2026-11-20, pracappsdesign v1.17)

| Route | Screen | Kind | Who | Notes |
|---|---|---|---|---|
| `/account` | My profile | settings | viewer | Account menu > My profile: name, e-mail, access, two-step sign-in, from PracAuth (read-only). The design system's `AccountProfile` |
| `/account/settings` | Account settings | settings | viewer | Account menu > Account settings: change password, Theme (Light / Dark / System), signed-in devices, Sign out everywhere. The design system's `AccountSettings` |

Account menu: full name (never the e-mail's local part), e-mail and access tag at the top; My profile, Account settings, Theme, then Sign out in red under a divider. Dark mode is on (`ThemeModeProvider` in `main.tsx`).
