# PostgreSQL Persistence Hardening Developer Guide

## New engine construction

Use the managed engine constructor when creating a new application/database engine:

```python
from app.core.managed_database_engine import (
    create_managed_async_engine,
)

engine = create_managed_async_engine(
    settings.database_url,
)
```

Do not create independent feature-module engines.

## Pool sizing

Total possible application connections are approximately:

`replicas × (pool_size + max_overflow)`

Add worker processes separately.

Keep headroom for:

- migrations,
- administration,
- monitoring,
- backup/restore utilities,
- emergency access.

Do not size each process up to PostgreSQL `max_connections`.

## Transactions

Keep transactions short.

Do not hold a database transaction open while:

- sending email,
- calling external APIs,
- waiting for file uploads,
- waiting for user interaction,
- performing long CPU work.

Use Outbox/Async Job patterns where necessary.

## Locking

Prefer optimistic concurrency.

Use pessimistic row locks only where a concrete invariant requires them.

Workers may use:

`FOR UPDATE SKIP LOCKED`

for bounded queue claiming.

## Migration workflow

Before merge/release:

```powershell
cd backend
python scripts/check_alembic_heads.py
python scripts/check_migration_safety.py
```

A migration warning requires human review.

An error requires either redesign or an explicit reviewed destructive marker.

## Expand-contract migration

For risky schema changes prefer:

1. add new nullable/additive structure,
2. deploy compatible application code,
3. backfill in bounded resumable batches,
4. verify,
5. switch reads/writes,
6. remove legacy structure in a later reviewed release.

Do not combine every stage into one lock-heavy migration.

## Indexes

Index foreign keys and common filter/order paths when evidence supports them.

Use partial indexes for active/unarchived subsets when query patterns justify them.

Do not create duplicate/overlapping indexes without reviewing existing definitions.

## JSONB

Use JSONB for bounded metadata/configuration.

Do not hide fields requiring:

- foreign keys,
- uniqueness,
- frequent joins,
- critical filtering,
- financial/legal invariants

inside JSONB.

## Retention

Register a domain-owned handler.

Example:

```python
retention_policy_registry.register(
    RetentionPolicyDefinition(
        key="mydomain.expired_artifacts",
        description="...",
        handler=purge_expired_artifacts,
        enabled_by_default=False,
    )
)
```

The handler must:

- use a deterministic cutoff,
- delete in bounded batches,
- support dry-run,
- preserve legal/audit/hold rules,
- report affected rows.

## Backfills

Large backfills belong in resumable operational code rather than giant transactional Alembic migrations.

Use stable ordering/checkpoints.

## Query performance

Use actual query plans and workload evidence.

Statistics such as `seq_scan` or `idx_scan` are inputs to analysis, not automatic decisions.
