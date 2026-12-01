# Part 06 - Shared shell on PracLedger + Periods matrix UI (request Phase 1 + Phase 2 UI)

**Run only after Feature Upgrade 4 is merged into main and `fu5-ledger` has been rebased onto it** (FU4 changes `packages/ui`, the user menu and puts the range picker on Ledger in its Part 04). If FU4 Part 04 already put the picker on Ledger, keep it; do not build a second picker.

## 6.1 Shell into `packages/ui` (one commit)
- Move the FU3 Finance Home shell pieces (Header with breadcrumb, grouped icon Sidebar, CommandPalette, NotificationsBell, UserMenu with display name + role, UiIcon set) into `packages/ui` as a new `AppShell` with data passed as props (nav sections, palette items, bell items, viewer). Finance Home switches to it with **no visual change** (re-run its mocked harness + axe and compare screenshots). The old `SuiteShell` stays for the other 16 apps (backwards compatible); migrating them is a proposed gap.
- Viewer data: whatever Finance Home reads today (`summary.viewer`) - if Ledger has no such call, add a small shared read (`GET /me` or similar if it exists; otherwise additive endpoint, documented).

## 6.2 PracLedger on the new shell (one commit)
- Split the 81-line `App.tsx` into `src/features/{trial,journals,accounts,periods}`; hash routes `#/trial`, `#/journals`, `#/accounts`, `#/periods` (keep `?tab=` working as an alias); breadcrumb per screen; palette entries for the four screens + accounts by code/name.
- vitest 5.0.2 for `apps/ledger` pure helpers; a mocked Playwright harness `apps/ledger/tests/screens.mock.cjs` (same pattern as finance-home, port of your choice not 5410/5470; stop it after).

## 6.3 Periods matrix (one commit)
- Rows = periods (range from the picker), columns = modules + GL; cells = status chips (Open / Soft-locked / Closed) with a lock icon and a tooltip "Closed by <name> on <date> - <reason>" (Part 01 events). Pending reopen shown on the cell.
- Row actions (permission-aware; hidden when the viewer lacks the permission, not dead): Close module..., Soft-lock all, Run pre-close checks, Lock GL (= the existing close run request-hard-close flow; link to PracClose where the flow lives), Request reopen (reason required).
- Pre-close checks panel (Part 02 endpoint): pass / warning / fail per check with figures and drill-down links into Bank / Billing / Payables / Inventory / Assets / Ledger.
- Bulk "Close all past periods of FY 2025-26" (FY from the data, not hard-coded): runs checks first, shows what will be soft-locked/closed and what blocks, confirmation dialog, then calls the per-period endpoints; partial failure reported per period.
- Year-end close panel on the FY's last period (Part 03 preview + post).

Screenshots (1440): ledger shell, periods matrix, matrix tooltip, pre-close checks panel with a failure, reopen request dialog, bulk close confirmation; 820 matrix.
