# Permission Registry & Naming

Status: Approved (SPEC-031, approved 2026-09-26)

## Purpose

Defines the single source of truth for permission keys and the naming rules that reconcile domain specifications (`project.read`) with the implemented backend (`office.project.read`).

## Canonical Key Format

```text
<namespace>.<resource>.<action>
```

| Segment | Rule | Examples |
|---|---|---|
| namespace | domain or platform area, lowercase snake_case | `office`, `personal`, `health`, `finance`, `banking`, `legal`, `family`, `asset`, `learning`, `travel`, `identity`, `organization`, `workspace`, `platform`, `search`, `relationship`, `document`, `automation`, `report`, `audit` |
| resource | singular noun, snake_case | `project`, `service_ticket`, `member`, `role` |
| action | verb from the controlled action list | `read`, `create`, `update`, `delete`, `archive`, `restore`, `assign`, `approve`, `reject`, `resolve`, `complete`, `reopen`, `export`, `import`, `share`, `download`, `upload`, `manage`, `administer`, `transfer`, `impersonate` |

Platform-core resources whose namespace equals the resource may use two segments (`workspace.read`, `workspace.member.manage` is three). New keys should prefer three segments.

`manage` means the full CRUD + lifecycle set for a resource and is used by administrative roles; fine-grained actions remain available for custom roles.

## Reconciliation Rule For Domain Specifications

Domain specifications written before SPEC-031 list "candidate permissions" in short form. They are interpreted as follows:

```text
short key            canonical key
project.read     ->  office.project.read
job.assign       ->  office.job.assign
appointment.read ->  health.appointment.read
health.read      ->  health.workspace.read
relationship.*   ->  relationship.*          (already namespaced)
```

Mapping: prefix with the specification area's namespace per the table below. When a domain spec is next amended, its keys must be rewritten in canonical form.

| Spec area | Namespace |
|---|---|
| 05-office/* | `office` |
| 06-personal/* | `personal` |
| 07-health-medical | `health` |
| 08-finance | `finance` |
| 09-banking | `banking` |
| 10-legal-compliance | `legal` |
| 11-family | `family` |
| 12-assets-property | `asset` |
| 13-learning | `learning` |
| 14-travel | `travel` |
| 15-cross-module-linking | `relationship` |
| 16-search-command-discovery | `search`, `command` |
| 17-notifications-automation-events | `notification`, `automation`, `event` |
| 18-reporting-analytics-insights | `report`, `dashboard`, `insight` |
| 21-files-documents-storage | `document`, `file` |
| 22-security-privacy-audit-compliance | `audit`, `security`, `privacy` |
| 25-enterprise-tenancy-rbac | `organization`, `platform`, `identity`, `workspace` |

## Registry

The registry is code: `backend/app/modules/identity_access/constants.py` (`DEFAULT_PERMISSIONS`) is the current implementation location and remains the single source. Requirements:

- every key has `key`, `resource`, `action`, `description`, `sensitive` flag,
- the registry is synced into the `permissions` table at startup/migration (upsert, never delete; deprecated keys are flagged),
- the registry is exported to `packages/permissions` for web and mobile as generated constants (never hand-written),
- OpenAPI operation metadata records the required permission(s) per route (`x-required-permissions`),
- CI fails when a route references a key missing from the registry, or when a registry key is undocumented in `spec/`.

## Organization And Platform Permission Namespaces

New keys introduced by SPEC-031:

```text
organization.read
organization.update
organization.settings.manage
organization.member.read
organization.member.invite
organization.member.manage
organization.member.revoke
organization.role.read
organization.role.manage
organization.role_assignment.read
organization.role_assignment.manage
organization.workspace.create
organization.workspace.read
organization.workspace.manage
organization.team.read
organization.team.manage
organization.policy.read
organization.policy.manage
organization.sso.manage
organization.scim.manage
organization.domain.manage
organization.service_account.manage
organization.entitlement.read
organization.billing.manage
organization.audit.read
organization.audit.export
organization.data.export
organization.deletion.request
organization.ownership.transfer
organization.support_access.approve

platform.organization.read
platform.organization.create
platform.organization.manage
platform.organization.suspend
platform.organization.purge
platform.user.read
platform.user.manage
platform.role.manage
platform.entitlement.manage
platform.feature_flag.manage
platform.security.manage
platform.audit.read
platform.support.impersonate
platform.break_glass.activate

workspace.read
workspace.update
workspace.archive
workspace.member.read
workspace.member.manage
workspace.role.read
workspace.role.manage
workspace.settings.manage
workspace.ownership.transfer

identity.user.read
identity.session.revoke
identity.mfa.reset

audit.read
audit.export
```

Keys marked sensitive: every `*.manage` in `organization.*`/`platform.*`, `*.export`, `*.purge`, `*.impersonate`, `*.break_glass.*`, `*.ownership.transfer`, `identity.mfa.reset`.

## Governance

- adding a key: spec update in the owning area + registry entry + role catalog update + tests,
- renaming: never; add a new key, mark the old one `deprecated_at`, keep granting both for one release,
- removing: only after no role references it and one release of deprecation,
- every key is documented in the owning spec area's permissions file.

## Acceptance Criteria

- one canonical key format is defined,
- the short-form reconciliation rule is normative,
- the registry location, sync, export and CI checks are defined,
- organization/platform/workspace/identity/audit keys are enumerated,
- key lifecycle governance is defined.
