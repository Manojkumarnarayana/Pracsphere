# Authorization Security

## Principle

Every protected resource is authorized server-side.

## Authorization Dimensions

Potential:

- user identity
- role
- permission
- organization
- workspace
- record ownership
- assignment
- explicit share
- family/dependant rule
- sensitive-domain policy
- record classification

## Object-Level Authorization

Access must be checked for each canonical record.

Example:

```text
GET /documents/{id}
```

must not rely only on possession of `id`.

## Function-Level Authorization

Administrative/action endpoints require explicit capability.

## Acceptance Criteria

- object-level authorization is universal,
- privilege-sensitive actions are separately authorized,
- collection queries are scoped before results are returned,
- links/relationships do not grant implicit access.
