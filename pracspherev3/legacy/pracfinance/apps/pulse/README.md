# PracPulse frontend

Vite + React + TypeScript frontend for financial statements, KPIs, comparisons and ledger drill-down.

## Development

From `pracfinance/`:

```bash
pnpm install
pnpm dev:pulse
```

The Vite development server proxies `/api` to the Python backend at `http://localhost:8000`.

## Batch 32 capabilities

- organisation/legal-entity/period context;
- dashboard summary;
- P&L;
- balance sheet;
- historical cash-flow summary;
- KPI dashboard;
- current-vs-previous period comparison;
- account-level journal/source drill-down;
- metric-definition setup;
- responsive loading/error states.

## Reporting correctness changes

- all statement, comparison, drill-down and cash queries explicitly read posted journals only;
- cash includes both PracBank and PracCash mapped ledger accounts;
- the misleading `Current Ratio` KPI was replaced by `Assets-to-Liabilities Ratio` because the chart of accounts does not yet classify current/non-current assets and liabilities.

## Current backend limitations

- cash-flow classification is currently source-type based, not a full direct/indirect cash-flow statement engine;
- custom metric definitions are stored but are not yet evaluated dynamically;
- current/non-current account classification is not modeled, so statutory current ratio/quick ratio are not calculated;
- cash-flow opening-to-closing reconciliation is not yet exposed as a dedicated reconciliation report;
- trend charts and multi-period time series are not yet exposed by the backend.

## Build

```bash
pnpm --filter @pracfinance/pulse build
```
