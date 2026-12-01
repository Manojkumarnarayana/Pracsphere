# PracGroup frontend

Vite + React + TypeScript frontend for multi-entity consolidation and group reporting.

## Batch 33 capabilities

- reporting-group setup and activation;
- group entity membership with ownership and consolidation method;
- account-to-group-account mapping;
- intercompany pair setup;
- draft/posted elimination entries;
- consolidated trial balance;
- consolidated P&L;
- consolidated balance sheet;
- explicit consolidation-run recording and run history;
- responsive operational UI.

## Correctness changes

- consolidation source movements explicitly read posted journals only;
- one group account code cannot silently combine incompatible account types;
- GET trial-balance/report reads no longer create consolidation-run rows;
- consolidation runs are recorded only through an explicit POST action;
- eliminations remain group-layer adjustments and never mutate source entity ledgers.

## Current limitations

- FX translation, exchange-rate tables and CTA are not implemented;
- the current equity/proportionate method uses ownership weighting and is not a complete statutory equity-method engine;
- no NCI calculation is implemented;
- intercompany pairs are configured, but automated balance matching/tolerance investigation is not yet implemented;
- elimination reversal workflow is not yet exposed;
- consolidation runs record version/period evidence but do not yet persist a frozen snapshot of every source balance/configuration input.

## Build

```bash
pnpm --filter @pracfinance/group build
```
