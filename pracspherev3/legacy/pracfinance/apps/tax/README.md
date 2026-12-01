# PracTax frontend

Vite + React + TypeScript frontend for tax configuration, tax transaction review, ledger reconciliation and filing workpapers.

## Development

From `pracfinance/`:

```bash
pnpm install
pnpm dev:tax
```

The Vite development server proxies `/api` to the Python backend at `http://localhost:8000`.

## Batch 28 capabilities

- organisation/legal-entity/period context;
- versioned, effective-dated tax-code master;
- jurisdiction, direction and control-account configuration;
- input/output tax transaction inquiry derived from posted Billing/Payables documents;
- period totals for output, input, withholding and net tax;
- tax workpaper generation;
- control-account reconciliation and variance visibility;
- rule-version visibility;
- internal export preparation states: draft, generated, ready;
- responsive loading/error states.

## Important status semantics

`draft`, `generated`, and `ready` are internal preparation states only.

They do not mean a tax return was filed, submitted, accepted, processed, or acknowledged by a tax authority. Authority acceptance must only be shown when an authoritative external response exists.

## Current backend limitations

- tax transactions are currently derived from posted Billing and Payables tax totals rather than line-level tax-code mapping;
- withholding datasets are modeled but not yet populated by source-specific withholding flows;
- workpaper export files are not generated yet; Batch 28 tracks preparation state only;
- no live GST/TDS/TCS authority submission integration is implemented;
- no authority acknowledgement/rejection workflow is implemented;
- tax-rule updates remain manual/versioned configuration rather than an automated statutory-rule feed.

## Build

```bash
pnpm --filter @pracfinance/tax build
```
