# PracClose

Period-close and financial-control frontend for PracFinance.

## Batch 37 capabilities

- organisation / legal entity / period context;
- prepare a close run and soft-lock the period;
- persistent readiness checklist with evidence;
- bank/import/count-variance controls;
- AR subledger-to-GL reconciliation;
- AP subledger-to-GL reconciliation;
- explicit hard-close request;
- maker-checker close approval;
- governed reopen request;
- controlled journal adjustment posting while soft locked;
- close and transition history.

Hard-close and reopen transitions cannot be performed through the normal Setup period-status endpoint.

## Development

```bash
pnpm --filter @pracfinance/close dev
```

## Build

```bash
pnpm --filter @pracfinance/close build
```
