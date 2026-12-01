# Pydantic Schema Standards

## Schema Categories

Recommended:

- Create schema
- Update/Patch schema
- Read schema
- Summary schema
- Query/filter schema
- Action request schema
- Action result schema

## Example

```text
TaskCreate
TaskUpdate
TaskRead
TaskSummary
TaskCompleteRequest
```

## Rules

- create schemas define required creation input,
- patch fields are optional unless explicitly required,
- read schemas may include derived fields,
- internal DB models must not leak accidentally,
- sensitive fields must be deliberately exposed.

## Validation

Pydantic validates shape and domain-adjacent constraints.

Deep business invariants belong in domain services.

## Acceptance Criteria

- schema roles are separated,
- DB models are not returned accidentally,
- patch semantics are clear,
- sensitive fields require deliberate inclusion.
