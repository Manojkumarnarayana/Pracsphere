# Batch 131 — Schedule III Division I Layouts

## Purpose

Batch 131 implements the remaining APP-14 statutory-layout gap by providing seeded Schedule III (Division I) statement layouts for Indian-company reporting.

## Why analysis-tag mapping is required

The existing layout engine could map only:

- whole account types; or
- explicit account IDs.

That is insufficient for Schedule III because statutory presentation requires finer heads such as trade receivables, inventories, borrowings, employee benefits, finance costs and depreciation.

Batch 131 therefore adds `analysis_tags` as a first-class statement-section mapping dimension.

## Mapping rules

A statement section may match an account by:

- account type;
- explicit account ID; or
- analysis tag.

Cash-flow `source_key` sections remain separate and cannot be mixed with account types, account IDs or analysis tags.

The same analysis tag cannot be assigned to more than one section in the same layout version.

If an account matches multiple sections through any combination of type, ID or tag, pack rendering rejects the layout instead of double counting the account.

## Seeded layouts

Each legal entity receives these layouts idempotently when statement layouts are listed:

- `schedule_iii_div_i_bs` — Schedule III Division I — Balance Sheet
- `schedule_iii_div_i_pnl` — Schedule III Division I — Statement of Profit and Loss

The seed is data-only and requires no migration.

## Balance-sheet tag families

The balance-sheet seed includes statutory presentation tags for major heads including:

- property, plant and equipment;
- capital work-in-progress;
- investment property;
- goodwill and intangible assets;
- non-current financial assets;
- deferred tax assets;
- other non-current assets;
- inventories;
- current financial assets;
- trade receivables;
- cash and cash equivalents;
- other bank balances;
- current tax assets;
- other current assets;
- equity share capital;
- other equity;
- current and non-current borrowings;
- current and non-current lease liabilities;
- current and non-current financial liabilities;
- current and non-current provisions;
- deferred tax liabilities;
- other current and non-current liabilities;
- current tax liabilities.

## Statement-of-profit-and-loss tag families

The P&L seed includes statutory presentation tags for:

- revenue from operations;
- other income;
- cost of materials consumed;
- purchases of stock-in-trade;
- changes in inventories;
- employee benefits expense;
- finance costs;
- depreciation and amortisation;
- other expenses;
- exceptional items;
- current tax;
- deferred tax.

## Conservative completeness

The engine does not infer statutory classification from account names.

An account without the required Schedule III tag is disclosed by the existing layout-completeness control as **Unmapped** and participates in the synthetic Unmapped line.

This preserves auditability and prevents silent or heuristic statutory classification.

## Existing layouts

Existing management P&L, balance-sheet and cash-flow layouts continue to work without modification because `analysis_tags` defaults to an empty list.

Existing account-movement consumers are unchanged. A dedicated layout movement query includes `Account.analysis_tags_json` only for statement-layout rendering.

## Validation

Focused tests verify:

- analysis-tag matching;
- multiple-section rejection across mixed mapping methods;
- duplicate-tag validation;
- both Schedule III Division I seeds exist;
- representative statutory tags are present;
- seeded tags are unique within each layout.

## Migration

None.

## Scope

No ledger posting, account-balance calculation, period close, tax computation, Companies Act filing workflow, cash-flow classification, governance, sharing, distribution or APP-15 consolidation semantics change.
