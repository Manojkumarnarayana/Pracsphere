# Link Lifecycle Rules

## Create

Creating a link must validate:

1. source record exists,
2. target record exists,
3. relationship type permits source/target types,
4. caller can read/link both sides,
5. workspace/scope rules allow linking,
6. duplicate relationship policy is satisfied.

## Update

Relationship metadata may be editable only if the relationship type permits it.

Changing source/target should normally create a new relationship rather than mutate historical identity.

## Unlink

Unlinking removes the relationship.

It must not delete either canonical record unless a separate source-domain action is explicitly invoked.

## Archive

Where relationship history matters, soft-delete/archive is preferred.

## Acceptance Criteria

- invalid links are rejected,
- duplicate links can be prevented,
- unlink does not cascade-delete source records,
- relationship history can be retained.
