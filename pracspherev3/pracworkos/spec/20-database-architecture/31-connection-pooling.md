# Connection Pooling

## Application

SQLAlchemy async/sync engine configuration must use bounded pools.

## Parameters

Potential:

- pool size
- max overflow
- timeout
- recycle
- pre-ping

## External Pooler

PgBouncer may be added where connection scale justifies it.

## Rule

Total connections across:

- API workers,
- background workers,
- migrations,
- admin tools

must remain within PostgreSQL capacity.

## Acceptance Criteria

- pools are environment-configured,
- connection exhaustion is observable,
- worker count and pool size are coordinated,
- external pooler remains optional.
