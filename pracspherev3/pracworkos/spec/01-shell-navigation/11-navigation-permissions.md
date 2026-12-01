# Navigation Permissions

## Principle

Navigation visibility and backend authorization are separate concerns.

Hiding a navigation item does not replace backend permission enforcement.

## Behavior

A user may:

- see a module and have read-only access,
- see a module and have create/edit access,
- not see a module because the workspace/module is disabled,
- not see a module because permission is absent.

## Deep Links

Direct URL access must still be checked by the backend.

## Workspace Membership

Workspace-scoped pages must validate membership or explicit access.

## Administration

Settings and administrative navigation should be shown only to users with the relevant administrative permissions.
