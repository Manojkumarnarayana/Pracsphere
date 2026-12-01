# Batch 112 — Governance Worker Scheduler & Singleton Lock

## Purpose

Batch 112 fixes APP-14A defect **GOV-3** without adding a governance node, lifecycle, policy table, or database migration.

Before this batch, the notification-governance worker exposed only a single `run_once()` execution. A deployment could invoke it manually, but the repository contained no supported long-running scheduler and no cross-process protection against overlapping worker executions.

## Scheduler

The new worker entrypoint is:

`pracfinance-notification-governance-worker`

Equivalent module execution:

`python -m app.workers.notification_scheduler`

The scheduler:

- runs one governance tick immediately at startup
- repeats every 300 seconds by default
- uses `PRACFINANCE_NOTIFICATION_GOVERNANCE_WORKER_INTERVAL_SECONDS` for cadence
- enforces a minimum interval of 60 seconds
- catches and logs tick failures so one transient failure does not terminate future scheduling
- handles SIGINT/SIGTERM and shuts down cleanly

## Singleton execution

Every tick obtains a PostgreSQL session-level advisory lock before invoking `notification_retries.run_once()`.

Default lock key:

`731122001`

Override:

`PRACFINANCE_NOTIFICATION_GOVERNANCE_WORKER_LOCK_KEY`

If another worker instance already holds the advisory lock, the tick is skipped rather than executed concurrently.

The lock is held on a dedicated database connection for the entire `run_once()` execution and is released in a `finally` block.

## Why a session-level advisory lock

The scheduler may be deployed with more than one replica for resilience. A process-local mutex would not protect against overlap across containers or hosts. PostgreSQL advisory locking provides a repository-native distributed singleton using the same database already required by PracFinance.

## Scope-freeze compliance

This batch:

- adds no governance node
- adds no governance lifecycle
- adds no governance database table
- adds no migration
- changes no Batch 102 terminal semantics
- changes no authority or segregation-of-duties rule
- changes no APP-14A case semantics

It only operationalizes the already-existing governance worker.

## Validation

Focused tests verify:

- a tick is skipped when the advisory lock is unavailable
- `run_once()` executes exactly once when the lock is acquired
- unsupported sub-minute scheduling is rejected

## Migration

None.
