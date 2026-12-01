# Relationship API Requirements

## Potential Resource Areas

- relationship types
- record type registry
- relationships
- related-record summaries
- link discovery/search
- relationship capabilities
- integrity checks

## Example Operations

- create relationship
- list relationships for record
- get safe related-record summaries
- unlink/archive relationship
- validate proposed relationship

## Pagination

Relationship collections must support pagination where needed.

## Idempotency

Create-link requests should support idempotency or duplicate prevention.

## Errors

Use structured errors for:

- unsupported relationship type
- invalid source/target type
- target not found
- access denied
- duplicate relationship
- cardinality violation
- inaccessible workspace
- archived source/target.
