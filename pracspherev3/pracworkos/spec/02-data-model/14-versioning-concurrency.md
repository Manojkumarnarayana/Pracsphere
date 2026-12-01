# Versioning & Concurrency

## Optimistic Concurrency

Records that may be edited concurrently should support optimistic concurrency.

Possible mechanisms:

- integer `version`,
- `updated_at` precondition,
- HTTP ETag / If-Match.

## Conflict Behavior

On conflicting updates, the API should not silently overwrite newer changes.

The client should receive a conflict response and enough information to reload/reconcile.

## Document Versions

Document/file versioning is separate from row concurrency.

A new document version may create a new immutable file object linked to the logical document.
