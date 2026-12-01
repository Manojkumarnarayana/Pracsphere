# Indexing, Query & Search Requirements

## Database Indexing

Indexes should be driven by actual query patterns.

Common candidates include:

- workspace_id
- owner_id
- assignee_id
- status
- due_at
- created_at
- updated_at
- reference_number
- foreign keys
- frequently used composite filters

## Pagination

Large collections must use pagination.

Cursor pagination is preferred for high-volume or frequently changing feeds where appropriate.

Offset pagination may be acceptable for smaller administrative tables.

## Sorting

APIs should define stable default sorting.

## Search

Search indexes may include:

- title
- reference
- description
- selected structured metadata

Sensitive content must not be indexed into a scope that exceeds its permissions.
