# Relationship API Guidelines

Potential API family:

```text
/relationships
/relationships/types
/relationships/validate
/records/:type/:id/relationships
/records/:type/:id/related
/records/search-linkable
```

## Create Request

Should include:

- source type/id
- target type/id
- relationship type
- optional metadata

## Response

Should include:

- relationship ID
- safe source summary
- safe target summary
- relationship label
- capabilities

## Important

The API must never return unrestricted target data solely because the records are linked.
