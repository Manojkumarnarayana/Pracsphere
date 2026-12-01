# Relationship Integrity Operations

## Do not repair links by editing domain records

`record_relationships` contains reference edges only.

Broken relationship repair must not change canonical domain ownership.

## Unresolved endpoints

A relationship can become unresolved when a target is:

- deleted,
- archived behind permissions,
- no longer accessible to the caller,
- temporarily missing a registered resolver.

The UI should omit inaccessible targets rather than leaking stored identifiers or titles.

## Orphan review

Operational orphan checks may inspect:

- source type/id,
- target type/id,
- relationship type,
- creation/removal timestamps.

Do not place sensitive endpoint content into repair logs.

## Duplicate active links

Active link uniqueness is protected through `relationship_key`.

For symmetric types, endpoint ordering is normalized before key creation.

## Removed relationships

Removed relationships are retained with:

- `removed_at`,
- `removed_by_user_id`,
- `removal_reason`.

The active unique key is cleared so the relationship may be recreated later.

## Resolver outage

If a domain resolver is unavailable:

- do not bypass it,
- do not expose raw target information,
- treat the target as unavailable,
- restore the resolver/registration.

## Sensitive records

Relationship maintenance must not log:

- medical details,
- bank identifiers,
- financial values,
- legal evidence content,
- travel document numbers,
- identity-document values.

Use record type and UUID only where operationally necessary.
