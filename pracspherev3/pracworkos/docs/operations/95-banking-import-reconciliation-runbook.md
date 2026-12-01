# Banking Import & Reconciliation Runbook

## Statement import

A statement import must retain:

- source statement ID,
- idempotency key,
- parser name,
- parser version.

Each source row must have:

- source row number,
- deterministic SHA-256 row hash,
- safe parsed payload,
- processing result.

Do not mark an import COMPLETED until row results have been counted.

Use PARTIAL when rows failed.

## Duplicate prevention

There are three separate dedupe controls:

1. account + statement file checksum,
2. workspace + import idempotency key,
3. account + Banking Transaction source fingerprint.

Do not disable these controls to "make an import work." Investigate the source identity first.

## Reconciliation

Reconciliation compares source Banking Transactions with optional Finance Transactions.

Completion requires no item in:

- UNMATCHED,
- REVIEW.

MATCHED and explicitly IGNORED records are considered resolved.

## Finance mapping

A Banking Transaction may map to one Finance Transaction.

Do not create another Finance Transaction merely because the same source row is re-imported.

## Sensitive logs

Operational logs should use:

- workspace ID,
- account ID,
- statement/import ID,
- row number,
- parser version,
- status,
- error code.

Avoid logging:

- full account numbers,
- full card numbers,
- balances unless required for controlled debugging,
- counterparties,
- statement narration,
- banking secrets.

## Parser changes

When parser behavior changes, increment `parser_version`.

Never silently reinterpret an old completed import under a different parser version.
