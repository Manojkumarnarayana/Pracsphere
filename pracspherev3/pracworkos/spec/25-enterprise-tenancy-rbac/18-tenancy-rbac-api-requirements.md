# Tenancy & RBAC API Requirements

Status: Approved (SPEC-031, approved 2026-09-26)

## Conventions

- base path `/api/v1`, problem-details errors, pagination, filtering and optimistic concurrency per `spec/19-api-contracts/`,
- organization routes are prefixed `/organizations/{organization_id}`; workspace routes remain `/workspaces/{workspace_id}` and derive the organization server-side (`05-tenant-context-resolution.md`),
- every operation declares `x-required-permissions` in OpenAPI,
- responses for administrative resources include `version`, `capabilities` and audit metadata.

## Current Principal

```text
GET  /me
```

Returns identity, profile, `organizations[]` (id, slug, name, kind, status, membership kind, roles, is_owner), `active_organization_id`, `workspaces[]` for the active organization (with roles and capability flags), navigation capabilities, feature flags, step-up state.

```text
POST /me/active-organization        { organization_id }
```

## Organizations

```text
GET    /organizations                          organizations the principal belongs to
POST   /organizations                          create (self-serve if allowed) -> owner
GET    /organizations/{id}
PATCH  /organizations/{id}                     organization.update
GET    /organizations/{id}/usage               organization.entitlement.read
GET    /organizations/{id}/entitlements        organization.entitlement.read
POST   /organizations/{id}/ownership-transfers organization.ownership.transfer (four-eyes aware)
POST   /organizations/{id}/deletion-requests   organization.deletion.request
DELETE /organizations/{id}/deletion-requests/{request_id}
POST   /organizations/{id}/exports             organization.data.export
GET    /organizations/{id}/exports/{export_id}
POST   /organizations/{id}/freeze | /unfreeze  organization owner
```

## Members, Invitations, Teams, Workspaces

```text
GET    /organizations/{id}/members
POST   /organizations/{id}/members            organization.member.manage (direct add of existing user)
PATCH  /organizations/{id}/members/{membership_id}   suspend / reactivate / kind
DELETE /organizations/{id}/members/{membership_id}   organization.member.revoke
GET    /organizations/{id}/invitations
POST   /organizations/{id}/invitations        organization.member.invite
DELETE /organizations/{id}/invitations/{invitation_id}
POST   /invitations/{token}/accept
GET    /organizations/{id}/teams
POST   /organizations/{id}/teams              organization.team.manage
...    /organizations/{id}/teams/{team_id}/members
GET    /organizations/{id}/workspaces
POST   /organizations/{id}/workspaces         organization.workspace.create
```

Existing PW-003 workspace member/role routes remain valid and are re-pointed to the generalized model.

## Roles, Permissions, Assignments

```text
GET    /permissions                                   registry (public to authenticated principals)
GET    /organizations/{id}/roles                      system + custom roles visible at this scope
POST   /organizations/{id}/roles                      organization.role.manage (custom, ORGANIZATION or WORKSPACE scope)
PATCH  /organizations/{id}/roles/{role_id}
POST   /organizations/{id}/roles/{role_id}/deprecate
GET    /organizations/{id}/role-assignments?principal_id&scope_type&scope_id&role_id&include_expired
POST   /organizations/{id}/role-assignments           organization.role_assignment.manage (or workspace.role.manage for WORKSPACE/TEAM scope)
DELETE /organizations/{id}/role-assignments/{assignment_id}
GET    /organizations/{id}/restrictions?record_type&record_id
POST   /organizations/{id}/restrictions               <namespace>.restriction.manage
DELETE /organizations/{id}/restrictions/{restriction_id}
GET    /authz/explain?principal_id&permission&record_type&record_id
GET    /workspaces/{workspace_id}/permissions/me      existing; now returns scope conditions
```

Assignment creation validates membership, scope match, guest_assignable, no-escalation (403 `ROLE_EXCEEDS_ASSIGNER`), separation of duties (409 `SEPARATION_OF_DUTIES_VIOLATION`) and expiry bounds.

## Policies, Identity, Security

```text
GET/PUT /organizations/{id}/security-policy            organization.policy.*
GET/PUT /organizations/{id}/settings                    organization.settings.manage
GET/PUT /organizations/{id}/sso                         organization.sso.manage
POST    /organizations/{id}/sso/test
GET/POST/DELETE /organizations/{id}/domains             organization.domain.manage
POST    /organizations/{id}/domains/{domain_id}/verify
GET/POST/DELETE /organizations/{id}/scim-tokens          organization.scim.manage
GET/POST/DELETE /organizations/{id}/service-accounts     organization.service_account.manage
POST    /organizations/{id}/service-accounts/{sa_id}/keys | /keys/{key_id}/revoke
GET/POST/PATCH /organizations/{id}/support-access-requests   request by platform_support, decide by organization.support_access.approve
POST    /organizations/{id}/sessions/revoke-all
GET     /organizations/{id}/audit-events?from&to&actor_id&action&resource_type&resource_id   organization.audit.read
POST    /organizations/{id}/audit-exports               organization.audit.export
GET/POST/PATCH /organizations/{id}/access-reviews
GET     /organizations/{id}/evidence-pack               organization.audit.export
SCIM    /scim/v2/Users, /scim/v2/Groups                 SCIM bearer token
```

## Platform

```text
GET/POST /platform/organizations                         platform.organization.*
PATCH    /platform/organizations/{id}/status             suspend / reinstate / read-only
POST     /platform/organizations/{id}/purge              platform.organization.purge (four-eyes)
GET/PUT  /platform/organizations/{id}/entitlements       platform.entitlement.manage
GET/PATCH /platform/users, /platform/users/{id}          platform.user.*
GET/PUT  /platform/feature-flags                         platform.feature_flag.manage
POST     /platform/break-glass                           platform.break_glass.activate
GET      /platform/audit-events                          platform.audit.read
```

## Headers

| Header | Direction | Rule |
|---|---|---|
| Authorization: Bearer | request | required |
| X-Organization-ID | request | optional hint; mismatch → 400 |
| X-Request-ID / X-Correlation-ID | both | existing |
| X-Step-Up-Token | request | proof of recent re-authentication for sensitive actions |

## Error Codes (additions)

```text
ORGANIZATION_NOT_FOUND, ORGANIZATION_SUSPENDED, ORGANIZATION_READ_ONLY, ORGANIZATION_PENDING_DELETION,
ORGANIZATION_CONTEXT_MISMATCH, MEMBERSHIP_INACTIVE, LAST_OWNER_PROTECTED, ROLE_EXCEEDS_ASSIGNER,
ROLE_SCOPE_MISMATCH, GUEST_ROLE_NOT_ALLOWED, SEPARATION_OF_DUTIES_VIOLATION, STEP_UP_REQUIRED,
ENTITLEMENT_REQUIRED, QUOTA_EXCEEDED, DOMAIN_ALREADY_CLAIMED, SSO_REQUIRED, SUPPORT_ACCESS_DENIED
```

## Acceptance Criteria

- `/me` exposes organizations and capability projection,
- organization, membership, team, role, assignment, restriction, policy, identity, audit, lifecycle and platform routes are enumerated with required permissions,
- SCIM base path is defined,
- error codes are enumerated,
- existing PW-003/PW-004 routes remain compatible.
