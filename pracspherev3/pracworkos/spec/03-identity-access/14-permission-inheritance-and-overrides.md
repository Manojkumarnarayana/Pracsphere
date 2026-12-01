# Permission Inheritance & Overrides

## Inheritance

Permissions are accumulated through role assignments at:

- platform scope
- organization scope
- workspace scope
- team scope
- explicit share (fixed capabilities on one record)

Grants are additive across scopes.

## Conflict Resolution

The deterministic precedence model is defined in `spec/25-enterprise-tenancy-rbac/10-authorization-policy-and-precedence.md`:

1. platform and organization state restrictions (suspended, read-only, module disabled, entitlement missing) cannot be overridden by any role,
2. an explicit deny (record restriction or classification policy) beats every grant, including owner roles,
3. grants are additive; the widest scope condition wins,
4. a share grants exactly the capabilities it encodes on exactly one record,
5. lower-level configuration (workspace, module) may only narrow what the organization allows,
6. missing or ambiguous context resolves to deny.

Custom roles cannot contain denies; denies exist only as record restrictions and classification policies, which keeps every decision explainable.

## Avoid

Avoid a model where permissions are impossible to explain.

The system should be able to answer:

> Why does this user have access?

and:

> Why was this user denied?

`GET /api/v1/authz/explain` returns the decision trace using the production decision function.
