# Batch 115 — Distribution Schedule Execution

## Purpose

Batch 115 fixes APP-14A **GOV-6** and APP-14 **GAP-PUL-07**.

PracPulse already stored an RFC 5545 `cadence_rrule` on each distribution schedule, but the recurrence rule was not evaluated and no background worker executed due schedules.

## Changes

### Server-side recurrence ownership

The backend now validates and evaluates `cadence_rrule` using RFC 5545 recurrence semantics.

The next run is computed from the stored recurrence rule and the prior due occurrence. API callers no longer supply an arbitrary `next_run_at` when manually running a due schedule.

### Worker execution

The existing singleton notification/governance worker now:

1. finds active schedules whose `next_run_at` is due;
2. processes them in deterministic due-time order;
3. materialises a distribution from the latest certified close-pack snapshot;
4. submits the distribution to `pending_approval`;
5. records `last_run_at`;
6. advances `next_run_at` from the stored RRULE;
7. reports due/run/failed counters.

Scheduled execution never auto-approves or auto-releases a financial-report distribution.

### Concurrency

Due-schedule processing runs inside the Batch 112 worker tick, which is already protected by a PostgreSQL advisory lock.

Rows are also selected with `FOR UPDATE SKIP LOCKED` to avoid duplicate work if schedule processing is invoked in another controlled path.

### Failure handling

A failed schedule increments the failed counter and does not terminate processing of later due schedules.

Schedules without a creating user are not executed automatically because distribution creation requires attributable requester identity.

## Scope

This batch changes distribution scheduling only.

It adds no governance layer, governance case, governance policy, or terminal outcome.

## Dependency

A new backend dependency is added:

`python-dateutil>=2.9,<3`

for RFC 5545 RRULE parsing and evaluation.

## Migration

None.

## Validation

Focused tests cover:

- monthly recurrence advancement;
- deterministic weekly recurrence;
- invalid RRULE rejection;
- finite RRULEs with no future occurrence.

APP-14 and APP-14A are updated to mark GAP-PUL-07 / GOV-6 fixed.
