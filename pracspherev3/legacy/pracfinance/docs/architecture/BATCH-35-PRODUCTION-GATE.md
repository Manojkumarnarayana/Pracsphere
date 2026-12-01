# Batch 35 — Cross-Module Production Hardening

## Goal

Turn the PracFinance suite from individually reviewed modules into a continuously validated workspace.

## Required CI gates

The `PracFinance Production Gate` workflow runs whenever PracFinance code or the gate itself changes.

### Backend gate

1. Provision PostgreSQL 16.
2. Install the backend with development/test dependencies.
3. Compile application and script modules.
4. Validate sequential SQL migration naming and transaction wrappers.
5. Apply every migration to a clean PostgreSQL database with `ON_ERROR_STOP=1`.
6. Validate that every `/api/v1/<module>` router has an explicit authorization mapping.
7. Run the complete backend pytest suite.
8. Import the FastAPI application successfully.

### Frontend gate

1. Install the isolated `pracfinance` pnpm workspace.
2. Run the workspace `pnpm build` command.
3. This executes TypeScript and Vite production builds for every package under `apps/*`.

## Security hardening

Authorization is fail-closed for unmapped API modules.

A future API router that is not added to `MODULE_PERMISSIONS` receives the sentinel deny permission and cannot accidentally become accessible merely because authentication succeeded.

The route-permission coverage script also fails CI when a discovered API module has no explicit permission mapping.

## Accounting hardening

The PracCash authoritative balance used for negative-cash enforcement now includes posted journals only.

This aligns it with the posted-actual policy already applied to Plan, Pulse and Group reporting.

## Evidence policy

A batch review may state that source files were inspected when that is all that occurred.

It may state that tests/builds passed only after the corresponding GitHub Actions jobs complete successfully.

## Remaining production gaps

Passing this gate demonstrates migration applicability, unit/contract tests, route-permission coverage and frontend compile/build health. It does not by itself prove:

- load/performance SLOs;
- browser end-to-end workflows;
- provider integration tests for external connectors;
- disaster recovery/restore execution;
- background-worker behavior;
- production secrets/identity-provider integration;
- full accounting close/UAT using representative business data.

Those require separate operational acceptance evidence.
