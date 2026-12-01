# Outbox & Inbox Tables

## Outbox

Potential columns:

- id
- event_id
- event_type
- event_version
- payload
- status
- created_at
- available_at
- published_at
- attempt_count
- last_error

## Inbox

Potential columns:

- consumer_name
- event_id
- status
- received_at
- processed_at
- attempt_count
- last_error

## Indexes

Outbox:

- status + available_at

Inbox:

- unique consumer_name + event_id

## Acceptance Criteria

- event publication is durable,
- consumer idempotency is durable,
- retry scans are indexed,
- old rows can be retained/purged by policy.
