# Security Principles

## Deny by Default

Access is denied unless explicitly permitted.

## Least Privilege

Users, services, workers and administrators receive only the permissions required.

## Separation of Duties

Where practical, separate:

- normal user actions,
- workspace administration,
- platform administration,
- production infrastructure operations,
- security/audit review.

## Defense in Depth

A single failure should not automatically expose sensitive data.

Potential layers:

- authentication,
- authorization,
- tenant scoping,
- DB constraints,
- encryption,
- network restrictions,
- audit,
- monitoring.

## Secure Defaults

New workspaces, records and features should choose private/restricted defaults when sensitivity is uncertain.

## Fail Securely

On security-related errors:

- deny access,
- avoid leaking resource existence,
- avoid exposing stack traces or secrets.

## Acceptance Criteria

- security principles are documented,
- default behavior is restrictive,
- roles/services follow least privilege,
- failures do not downgrade security silently.
