# Permission Model

## Purpose

Permissions represent atomic capabilities.

## Permission Naming

Use stable machine-readable identifiers from the permission registry.

Canonical pattern (SPEC-031):

```text
<namespace>.<resource>.<action>
```

Examples:

```text
office.project.read
office.project.create
office.project.update
office.project.delete
office.service_ticket.read
office.service_ticket.assign
office.service_ticket.resolve
office.job.read
office.job.create
office.job.assign
office.task.complete
office.approval.request
office.approval.decide
document.download
document.share
workspace.member.manage
organization.member.invite
organization.role.manage
```

Short-form keys in older domain specifications (`project.read`) are interpreted by prefixing the area namespace; see `spec/25-enterprise-tenancy-rbac/08-permission-registry-and-naming.md`. The registry lives in code (`backend/app/modules/identity_access/constants.py`) and is exported to `packages/permissions`.

## Permission Categories

Common actions include:

- read
- create
- update
- delete
- archive
- restore
- assign
- approve
- reject
- resolve
- export
- import
- share
- administer

## Wildcards

`*` and `<namespace>.<resource>.*` are valid only inside system role definitions. Custom roles list explicit keys.

## Rule

Permissions should be stable even if UI labels change. Keys are never renamed; deprecated keys are replaced and retired after one release.

## Backend Enforcement

Every privileged business action must be authorized in the backend.

Frontend hiding or disabling is only a usability layer.
