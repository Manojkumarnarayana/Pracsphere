# Search Permissions & Security

## Principle

Search authorization must be at least as strict as direct-record authorization.

## Required Checks

Search results must account for:

- user identity
- organization scope
- workspace membership
- role
- record-level sharing
- sensitive-domain restrictions
- archived/deleted visibility
- dependant/member-specific restrictions

## Sensitive Results

Results may return reduced summaries.

Examples:

- Health: generic label/date only
- Banking: masked account reference
- Legal: title/reference only where permitted
- Personal Journal: no result if entry is non-searchable
- Documents & IDs: masked document reference

## Permission Changes

When permissions change, stale search visibility must be corrected promptly.

## Acceptance Criteria

- search cannot reveal inaccessible record titles,
- preview fields are permission-safe,
- membership changes update discoverability,
- sensitive domains support reduced summaries.
