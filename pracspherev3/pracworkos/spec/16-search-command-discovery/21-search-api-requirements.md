# Search & Command API Requirements

## Potential APIs

```text
/search
/search/suggestions
/search/recent
/search/history
/search/saved
/search/reindex
/commands
/commands/execute
/commands/suggestions
```

## Search Request

Potential fields:

- query
- workspace scope
- record types
- filters
- sort
- page/cursor
- page size

## Search Response

Potential fields:

- results
- grouped results
- total/estimated count
- facets
- suggestions
- cursor
- query metadata

## Command Execution

Backend commands should use explicit command/action contracts rather than arbitrary code execution.

## Errors

Use structured errors for:

- invalid filter
- unsupported record type
- inaccessible workspace
- command unavailable
- invalid command arguments
- stale context
- search service unavailable.
