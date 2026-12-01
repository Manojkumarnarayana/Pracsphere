# Part 05 - Chart of accounts hierarchy, opening balances, trial balance backend (request Phases 3 + 5 backend) - closes GAP-ACC-02, GAP-ACC-05, GAP-ACC-10

## 5.1 Account hierarchy and properties (one commit, migration)
- `account_groups(id, entity, parent_id, code, name, kind group|sub_group, account_type, schedule_iii_head NULL, sort_order, active)`; `accounts.group_id NULL`. Schedule III heads come from `modules/financials/heads.py` (validate against it; do not create a second list). Seed a default tree per entity from `account_type` + the existing Schedule III mapping in the latest `fin_pack_versions.inputs_json` where one exists; accounts with no mapping go to an "Unmapped" sub-group of their type (never guess a head).
- Additive account columns: `normal_balance` (`debit|credit`, default from account_type), `is_control` + `control_module` (BILLING/PAYABLES/...; seed from `automate/vouchers/control.py` and the Billing/Payables/Expenses settings), `gst_tag`, `tds_tag`, `cost_centre_required`.
- Rules: a control account cannot be posted by a **manual** journal (sub-modules and close/year-end may) - enforced in the manual journal endpoint and drafts, not in `post_journal`; `cost_centre_required` -> manual journal lines need a `cost_centre` dimension.
- Deactivate guard: refuse if balance != 0 (as of today, `BALANCE_AFFECTING_STATUSES`) or the account is used by an open document / setting (billing/payables/expense settings, bank account ledger, suspense/settlement accounts, retained earnings) - list what blocks.
- Endpoints: groups CRUD + tree with counts (`GET /setup/account-groups/tree`), account PATCH extended (group, properties; `code`/`account_type` still not editable once posted to). Every change audited with before/after.

## 5.2 Opening balances per FY (one commit)
- `opening_balance_batches` (entity, FY, status draft|posted, lines account+Dr/Cr, created/posted by). Validation Dr = Cr; only balance-sheet accounts (P&L opening is zero - Part 03); only for the **first FY of the books** or an FY with no earlier posted journals (otherwise opening comes from the ledger - refuse with a clear message).
- Posting creates one journal `voucher_type='opening'`, `source_type='ledger.opening_balance'`, dated the FY start, through `post_journal` (period rules apply). Re-posting = reverse + post (immutable).
- NIVAH note: its books came from Tally loaders; check how its opening is represented today before deciding anything for it - report, do not post anything to real data.

## 5.3 Trial balance with opening/closing + groups + ledger drill (one commit)
- `GET /accounting/trial-balance` additive fields per account: `opening` (balance before `from_date`), `debit`, `credit`, `closing`, `normal_balance`, `abnormal` (asset/expense closing credit, liability/income/equity closing debit), `group_path`. Additive totals: opening, closing. Accounts with opening but no movement are included (today only accounts with movement are). Param `include_zero` (default false = today's list + accounts with an opening/closing).
- `group_by=group` returns the tree with subtotals; default stays flat.
- `GET /accounting/account-ledger?account_id&from_date&to_date` (new; or additive on drilldown with `order=asc&running=true` - pick one): opening row, lines oldest first with voucher number, narration, source type/id and a source link target, running balance, closing row; cursor paging.
- Exports: `GET /accounting/trial-balance/export?format=xlsx|pdf&...` rendered with `openpyxl` / `reportlab` (as Pulse does; reuse its helpers if generic), Dr/Cr suffix and Indian grouping, entity + range + generated-at header.
- Invariant test: opening + debit - credit = closing for every account, and sum(opening)=0, sum(closing)=0.

Tests: hierarchy seed (unmapped bucket), deactivate guard cases, control-account manual posting refused, cost-centre required, opening batch validation/first-FY rule/posting, TB opening/closing invariant, abnormal flag, grouped subtotals equal flat totals, account ledger running balance, export returns valid xlsx/pdf.
