# Date, Time & Timezone Standards

## Instants

Use:

```text
timestamptz
```

for actual points in time.

Store in UTC semantics.

## Date-Only

Use:

```text
date
```

for concepts such as:

- birthday,
- expiry date,
- filing due date where no time exists,
- acquisition date.

## Timezone

Persist timezone identifiers where recurrence or local scheduling semantics require them.

Example:

```text
Asia/Kolkata
```

## Recurrence

A recurrence rule may need:

- local timezone,
- local scheduled time,
- start date,
- recurrence definition.

## Acceptance Criteria

- instant vs date-only is explicit,
- recurrence preserves timezone,
- application converts for display,
- no naive timestamp ambiguity.
