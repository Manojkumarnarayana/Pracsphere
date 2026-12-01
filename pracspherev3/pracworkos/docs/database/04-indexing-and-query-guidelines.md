# Indexing & Query Guidelines

## Index for Real Access Patterns

Indexes should follow observed and expected query patterns.

Common examples:

```text
(workspace_id, status)
(workspace_id, due_at)
(assignee_id, status)
(owner_id, updated_at)
(record_type, record_id)
```

Final index choices depend on actual table designs.

## Query Practices

- avoid unbounded list endpoints,
- avoid N+1 queries,
- use explicit eager loading where justified,
- inspect query plans for slow paths,
- keep sorting deterministic.

## Search

Initial search may use PostgreSQL capabilities.

A dedicated search service should only be introduced when product requirements justify the operational complexity.
