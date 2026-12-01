# Data Integrity Guidelines

## Database Responsibilities

The database should protect stable invariants such as:

- uniqueness,
- required relationships,
- non-null requirements,
- referential integrity,
- safe ranges where appropriate.

## Application Responsibilities

The backend service/domain layer should protect:

- permissions,
- workflow rules,
- state transitions,
- conditional business constraints,
- cross-module semantics.

## Transactions

Operations changing multiple dependent records should use database transactions where atomicity is required.

## Idempotency

External event processing and repeatable commands should use idempotency strategies to prevent duplicate side effects.
