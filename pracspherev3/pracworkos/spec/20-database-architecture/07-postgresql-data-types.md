# PostgreSQL Data Type Standards

## Recommended Types

- UUID -> `uuid`
- Short text -> `varchar` only when max length is meaningful
- General text -> `text`
- Boolean -> `boolean`
- Integer counts -> `integer` / `bigint`
- Money -> `numeric(p,s)`
- Date-only -> `date`
- Timestamp -> `timestamptz`
- JSON -> `jsonb`
- IP where needed -> `inet`
- Arrays -> only where relational modeling is not better

## Avoid

- `timestamp without time zone` for real instants
- `float`/`double precision` for money
- arbitrary huge varchar lengths with no semantic value
- serialized blobs for structured relational data

## Acceptance Criteria

- type choices are consistent,
- timezone-aware instants use timestamptz,
- money uses numeric,
- JSON is deliberate rather than default.
