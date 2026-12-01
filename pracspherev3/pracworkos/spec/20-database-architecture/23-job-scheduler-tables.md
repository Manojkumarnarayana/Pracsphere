# Job & Scheduler Tables

## Job Fields

Potential:

- id
- job_type
- status
- scheduled_for
- claimed_at
- claimed_by
- started_at
- completed_at
- attempt_count
- max_attempts
- next_retry_at
- payload/reference
- error_summary
- idempotency_key

## Claiming

Workers need concurrency-safe claiming.

Potential strategies:

- row locking,
- `FOR UPDATE SKIP LOCKED`,
- atomic status update.

## Acceptance Criteria

- duplicate execution is controlled,
- job claiming scales horizontally,
- retries are indexed,
- stuck jobs are detectable.
