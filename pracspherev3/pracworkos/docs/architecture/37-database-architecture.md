# Database Architecture

## Technology

PracWorkOS uses PostgreSQL as the canonical relational store.

Recommended backend stack:

```text
FastAPI
  |
  v
SQLAlchemy 2
  |
  v
PostgreSQL
```

Schema changes use Alembic.

## Logical Ownership

Tables are logically owned by domain modules even when physically located in one PostgreSQL schema.

## Key Conventions

- UUID primary keys
- timestamptz for instants
- date for date-only values
- numeric for money
- explicit currency
- foreign keys for strong relationships
- controlled JSONB
- version columns for optimistic concurrency
- archive over destructive delete for historical records
