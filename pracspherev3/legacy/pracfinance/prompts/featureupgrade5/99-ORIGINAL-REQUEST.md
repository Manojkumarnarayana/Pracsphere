PracLedger — upgrade to enterprise GL + module-wise period close. Do not remove existing features or data. Read the current PracLedger screens (Trial Balance, Journals, Accounts, Periods), the posting engine, period/lock model and PracClose before changing anything. One commit per phase.

PHASE 1 — Shell consistency
- Use the same shell as the new Finance Home: grouped sidebar with icons, breadcrumb, Search (Ctrl K), Apps grid, notifications, user menu with display name + role.
- Replace the month-only Period dropdown with the shared period/range picker (presets, FY, quarters, custom range, URL-persisted).

PHASE 2 — Module-wise period close (core)
Data model:
- period_module_status(entity_id, period_id, module, status, changed_by, changed_at, reason, approved_by)
- modules: BANK, CASH, BILLING (AR), PAYABLES (AP), EXPENSES, INVENTORY, ASSETS, TAX, GL
- status: OPEN → SOFT_CLOSED → LOCKED (and REOPENED back to OPEN with audit)
Rules (enforced in the posting engine, server-side, not just UI):
- A module cannot post (or edit/delete) any document dated in a period where that module is SOFT_CLOSED or LOCKED. Return a clear error: "PracBilling is closed for Sep 2026 — ask an approver to reopen".
- SOFT_CLOSED: only users with 'period.adjust' permission can post adjusting journals; everything else blocked.
- GL can only be closed when all sub-modules for that period are SOFT_CLOSED/LOCKED AND pre-close checks pass:
  • bank reconciliation complete (no unreconciled items dated in the period, or explicitly accepted)
  • control accounts tie: AR control = PracBilling open balances, AP control = PracPayables, Bank GL = PracBank statement balance, Inventory GL = PracInventory valuation, Fixed assets GL = PracAssets register
  • suspense account balance = 0 or explained
  • no draft/unposted documents in the period
- Close order enforced: cannot close a month while an earlier month is still open (configurable warning vs block).
- Reopen: requires reason + second-person approval (maker-checker), writes audit trail, notifies the closer. Reopening a module re-opens GL for that period automatically.
- Year-end close: after Mar GL lock, generate closing entry moving P&L to Retained Earnings, carry forward balance-sheet opening balances into the new FY, lock the FY. Idempotent and reversible only via approved reopen.
UI:
- Periods screen becomes a matrix: rows = periods, columns = modules + GL, cells = status chips (Open / Soft-closed / Locked) with lock icon, tooltip showing who/when.
- Row actions: "Close module…", "Soft-close all", "Run pre-close checks", "Lock GL", "Request reopen".
- Pre-close checks panel with pass/fail per check and drill-down links.
- Bulk action to close all past FY 2025-26 periods (with checks + confirmation).
- Each other app (Bank, Billing, Payables, etc.) shows a banner when viewing a closed period and disables create/edit buttons.
- Finance Home "past periods open" banner and PracClose readiness read from this model.

PHASE 3 — Trial Balance
- Columns: Opening | Debit | Credit | Closing for the selected range (opening = balance before range start).
- Group by Schedule III heads / account groups with collapsible subtotals; toggle flat view.
- Click any amount → account ledger (date, voucher, narration, source doc link, running balance) → voucher detail.
- Abnormal balance warning icon (asset/expense with credit balance, liability/income/equity with debit balance), with a filter "Show abnormal only".
- Dr/Cr suffix display option instead of negative numbers (Indian practice: "₹9,833.28 Cr").
- Export to Excel and PDF; zero-balance accounts hidden toggle.

PHASE 4 — Journals
- Header: voucher type (Journal / Adjustment / Reversal / Opening), voucher number from a document series, date, narration (required), reference, attachments.
- Maker-checker: manual journals go to "Pending approval" (configurable: always / above ₹X / off); approver cannot be the creator. Reuse existing approval framework.
- Reverse journal (one click, linked), auto-reversing journal (reverse on 1st of next period), recurring journals (monthly schedule), copy journal.
- Block posting into closed periods per Phase 2 rules; show period status next to the date field.
- Journal history: filters (date range, source, status, user, amount), search, pagination beyond 200.

PHASE 5 — Chart of Accounts
- Hierarchy: Group → Sub-group → Ledger, mapped to Schedule III line items; tree view with counts.
- Create / edit / deactivate (block deactivation if balance ≠ 0 or used in open documents); audit every change.
- Opening balances screen per FY with Dr = Cr validation.
- Account properties: normal balance side, control account flag (posting only via sub-module), GST/TDS tags, cost-centre required flag.

TESTS & DELIVERY
- Server-side tests: posting blocked per module/status, GL close blocked when checks fail, reopen requires approval, year-end closing entry correct, opening balances carried forward, TB opening+movement=closing.
- Run lint, type-check, tests. Do not invent APIs — stub behind feature flags and list missing backend pieces.
- Report files changed per phase and screenshots of: period close matrix, pre-close checks, trial balance (grouped, with opening/closing), journal approval flow.