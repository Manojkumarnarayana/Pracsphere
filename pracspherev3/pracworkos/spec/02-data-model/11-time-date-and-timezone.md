# Time, Date & Timezone Model

## Storage

Timestamps must be stored as timezone-aware UTC timestamps.

## Display

Clients display timestamps in the user's configured timezone.

## Date-Only Values

Use a date-only type for values that are conceptually dates without time.

Examples:

- birthday
- anniversary
- target date where time is irrelevant
- document issue date
- passport expiry date

## Time-Only Values

Use time-only values only when they are independent of a specific date and timezone semantics are clear.

## Recurrence

Recurring schedules must explicitly define:

- timezone,
- frequency,
- start,
- optional end,
- recurrence rules,
- exception handling.

## Day Boundary

"Today" is evaluated according to the user's effective timezone, not blindly by UTC date.
