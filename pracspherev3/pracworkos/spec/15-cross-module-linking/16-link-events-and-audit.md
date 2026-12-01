# Relationship Events & Audit

## Events

Potential:

- RelationshipCreated
- RelationshipUpdated
- RelationshipArchived
- RelationshipRestored
- RelationshipValidationFailed

## Audit Fields

Potential:

- actor
- timestamp
- source record
- target record
- relationship type
- previous metadata
- new metadata
- reason where applicable
- correlation ID

## Activity

Not every relationship event needs a noisy end-user notification.

Activity visibility should depend on business significance.

## Acceptance Criteria

- link changes are auditable,
- actor/time/type are preserved,
- sensitive metadata is minimized,
- events can feed automation where allowed.
