# Batch 35 Validation Evidence

Date: 2026-09-28

## Source validation completed

- Migration directory contains a contiguous sequence from 001 through 020.
- Migration-safety script remains present and is included in the new production gate.
- Every current PracFinance API module is represented in the authorization permission map.
- Unknown future API modules now fail closed through the unmapped-module deny permission.
- A route-permission coverage script was added so new routers require explicit permission mapping.
- PracCash negative-balance enforcement now derives authoritative cash from posted journals only.
- The PracFinance workspace build command targets all packages under apps/*.

## GitHub Actions execution attempt

A new workflow, `PracFinance Production Gate`, was added with:

- PostgreSQL 16 service;
- clean application of migrations 001-020;
- backend compile check;
- migration sequence check;
- route permission coverage check;
- complete pytest run;
- FastAPI import check;
- pnpm install for the isolated PracFinance workspace;
- TypeScript/Vite build for every frontend app.

The workflow was triggered on the Batch 35 feature branch.

At the time of this batch, repository GitHub Actions were failing at runner/job startup before any workflow step executed. The pre-existing repository `CI` workflow showed the same condition for its backend, frontend and client-portal jobs (completed as failure with zero executed steps). The PracFinance gate likewise could not obtain a runner/job execution.

Therefore this batch does **not** claim that pytest, PostgreSQL migration application, or frontend builds passed. The workflow is installed so those checks will execute automatically after the repository-level Actions runner/startup issue is resolved.

## Acceptance status

Code hardening: complete.

Automated runtime/build evidence: blocked by repository-level GitHub Actions startup failure, not by a reported PracFinance test/build assertion.

No green-build claim is made.
