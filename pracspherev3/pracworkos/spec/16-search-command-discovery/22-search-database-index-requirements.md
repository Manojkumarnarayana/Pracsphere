# Search Database & Index Requirements

## Initial PostgreSQL Strategy

PracWorkOS may begin with PostgreSQL capabilities where sufficient:

- B-tree indexes
- trigram indexes
- full-text search vectors
- materialized/projection tables where appropriate

## Search Projection Table

Potential fields:

```text
record_type
record_id
workspace_id
title
reference
searchable_text
status
tags
permissions_scope
updated_at
index_version
```

## Dedicated Search Engine

A dedicated engine may be adopted later if requirements justify it.

Migration must preserve:

- record identities,
- permission filtering,
- ranking semantics where possible,
- operational fallback.

## Acceptance Criteria

- PostgreSQL-first path is documented,
- indexes are purpose-built,
- search projection is not canonical data,
- migration path remains possible.
