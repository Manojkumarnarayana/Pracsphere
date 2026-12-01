# PW-032 — Enterprise RBAC Generalization (ENT-2)

Status: Complete
Date: 2026-09-27
Source: SPEC-031 / ENT-2

## Implemented

- generalized `role_assignments` across PLATFORM, ORGANIZATION, WORKSPACE and TEAM scopes,
- migration of legacy `membership_roles` into WORKSPACE assignments,
- continued legacy dual-write compatibility for existing workspace role APIs,
- role-permission `scope_condition`,
- organization-aware role key uniqueness with system-role uniqueness,
- permission sensitivity/deprecation metadata,
- canonical organization/platform/core enterprise permission registry,
- organization owner/admin/security/billing/auditor/member roles,
- platform owner/admin/security/support/auditor roles,
- team lead/member roles,
- organization-scoped Team and TeamMembership persistence,
- record-level explicit restrictions,
- ordered enterprise authorization decision engine,
- explicit-deny precedence,
- cumulative SELF → ASSIGNED → TEAM → WORKSPACE → ORGANIZATION scope semantics,
- active assignment expiry/revocation handling,
- organization/workspace/team membership gates,
- existing `AuthorizationService.require(user, workspace, key)` routed through the enterprise decision engine,
- `require_organization_permission` dependency,
- `/authz/explain` reusing the production decision function,
- permission registry API,
- custom organization/workspace/team roles with no-escalation checks,
- generalized role assignment/list/revoke APIs,
- team administration APIs,
- restriction administration APIs,
- `/identity/me` organization and role projection,
- startup synchronization of canonical permission and system-role definitions,
- tests, PowerShell verification and root CI gate.

- canonical PLATFORM organization bootstrap and explicit `bootstrap_platform_owner.py --email ...` operator flow,
- organization member list/add/suspend/reactivate/revoke APIs with owner protection,
- immediate baseline role restoration when a membership is reactivated,
- active-organization switching for the current principal,
- `/identity/me` active organization, accessible workspaces, roles and policy-derived capability projection,
- tenant lifecycle gates for inactive principals, READ_ONLY organizations and archived workspaces,
- RESTRICTED record classification clearance through `<namespace>.restricted.read`,
- migration repair ensuring every active workspace collaborator is also an active organization member,
- migration repair/backfill for existing custom workspace roles into organization ownership.

## Primary APIs

- `GET /api/v1/permissions`
- `GET/POST /api/v1/organizations/{organization_id}/roles`
- `POST /api/v1/organizations/{organization_id}/roles/{role_id}/deprecate`
- `GET/POST /api/v1/organizations/{organization_id}/role-assignments`
- `DELETE /api/v1/organizations/{organization_id}/role-assignments/{assignment_id}`
- `GET/POST /api/v1/organizations/{organization_id}/restrictions`
- `GET/POST /api/v1/organizations/{organization_id}/teams`
- `POST/DELETE /api/v1/organizations/{organization_id}/teams/{team_id}/members...`
- `GET /api/v1/authz/explain`
- existing workspace permission routes remain compatible.

## Security Boundaries

- owner/grants-all roles cannot be assigned through the generic assignment API,
- platform roles cannot be assigned through organization-scoped APIs,
- guest memberships may only receive guest-assignable roles,
- assignment scope must match the role scope,
- workspace assignments require active workspace membership,
- team assignments require active team membership,
- custom role creators may only include permissions they effectively hold,
- explicit record restrictions override grants,
- expired/revoked assignments are ignored.

## Compatibility

The legacy `membership_roles` table remains for one compatibility release and new workspace role writes are mirrored into `role_assignments`. Contract cleanup remains a later migration step.

## Deferred To ENT-3 / ENT-4

- domain-table organization scoping and FORCE RLS are ENT-3,
- search/cache/storage/queue tenant isolation is ENT-3,
- MFA step-up enforcement, SSO/SCIM/service identities and enterprise lifecycle are ENT-4.
