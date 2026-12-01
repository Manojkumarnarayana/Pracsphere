# Optimistic Concurrency

## Version Column

Recommended:

```text
version integer NOT NULL DEFAULT 1
```

Increment on meaningful mutation.

## Update Pattern

Conceptually:

```sql
UPDATE tasks
SET ..., version = version + 1
WHERE id = :id
  AND version = :expected_version;
```

Zero affected rows indicates stale state or missing record.

## Acceptance Criteria

- mutable canonical records support concurrency strategy,
- stale updates are detectable,
- service maps conflict to API 409,
- background workers also honor concurrency where required.
