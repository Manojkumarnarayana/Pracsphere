# PostgreSQL Type Guidelines

## Identifiers

Use PostgreSQL UUID for canonical IDs.

## Text

Use text/varchar according to practical constraints.

Do not impose arbitrary tiny lengths unless there is a real domain rule.

## Money

Use NUMERIC/DECIMAL.

Do not use FLOAT/DOUBLE for currency.

## Boolean

Use boolean.

## Dates

Use:

- DATE for date-only values,
- TIMESTAMPTZ for timezone-aware timestamps.

## Enumerations

Prefer application/domain enums plus database checks where appropriate.

Native PostgreSQL enums should be used only when their migration trade-offs are acceptable.

## Structured Flexible Data

Use JSONB only where justified.

## Arrays

PostgreSQL arrays may be useful for tightly bounded technical cases, but relational modeling is preferred for queryable business relationships.
