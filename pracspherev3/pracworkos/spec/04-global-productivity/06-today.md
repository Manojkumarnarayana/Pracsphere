# Today

## Purpose

Today shows items that require attention during the user's current local day.

## Timezone

Today must use the user's effective timezone.

It must not blindly use the UTC calendar date.

## Potential Sections

- due today
- overdue
- today's events
- today's reminders
- approvals requiring action
- recurring items scheduled today
- high-priority work
- personal tasks
- office tasks
- important dates

## Inclusion Rules

A record may appear in Today because:

- due_at falls today,
- event occurs today,
- reminder triggers today,
- recurring occurrence is scheduled today,
- explicit start date is today,
- domain rule marks it attention-worthy today.

## Completed Items

The user may optionally show/hide completed-today items.

## Acceptance Criteria

- timezone correct,
- no duplicate canonical records,
- clear grouping,
- overdue is distinguishable from due today,
- actions update source records.
