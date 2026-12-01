# Storage Classes & Lifecycle

## Potential Classes

- Hot / Standard
- Infrequent Access
- Archive / Cold

## Lifecycle

Older inactive versions may transition to cheaper storage where provider supports it.

## Constraints

Cold/archive retrieval may be slower.

UI/API must not claim immediate availability if restore is required.

## Acceptance Criteria

- storage class is internal metadata,
- retrieval expectations are exposed when needed,
- lifecycle policies do not violate legal hold/retention.
