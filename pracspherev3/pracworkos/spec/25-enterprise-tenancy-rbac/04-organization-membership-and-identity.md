# Organization Membership & Identity

Status: Approved (SPEC-031, approved 2026-09-26)

## Purpose

Defines how identities join, exist in and leave organizations, and how organization membership relates to workspace membership.

## Principals

A principal is anything that can be authorized:

| Principal type | Description | Authenticates via |
|---|---|---|
| user | human, global identity | password, SSO, passkey, MFA |
| service_identity | non-human identity owned by one organization (or the platform) | API key / client credentials |
| external_user | human whose identity is hosted by the platform but whose access is guest-only inside a host organization | same as user, with guest constraints |

`external_user` is a user whose membership in the host organization has `membership_kind = GUEST`. It is not a separate identity table.

## Organization Membership

Table: `organization_memberships`

| Field | Rule |
|---|---|
| id | UUID |
| organization_id | required |
| principal_type, principal_id | user or service identity |
| membership_kind | MEMBER, GUEST, SERVICE |
| status | INVITED, ACTIVE, SUSPENDED, REVOKED |
| is_owner | true for organization owners (denormalized from role assignment for constraint checks) |
| invited_by, invited_at, joined_at, suspended_at, revoked_at | lifecycle timestamps |
| source | MANUAL, INVITATION, SSO_JIT, SCIM, BOOTSTRAP |
| external_id | SCIM/IdP identifier where provisioned externally |
| version | optimistic concurrency |

Uniqueness: one membership per (organization_id, principal_type, principal_id).

## Rules

1. Workspace membership requires an ACTIVE organization membership in the workspace's organization. Revoking or suspending the organization membership suspends every workspace membership beneath it.
2. A GUEST may hold workspace memberships only with roles whose `guest_assignable = true` (see `09-system-role-catalog.md`).
3. A SERVICE membership cannot hold owner roles and cannot log in interactively.
4. SCIM-managed memberships are read-only to organization administrators in the UI except for role assignment, unless the organization disables SCIM.
5. Removing the last `organization_owner` is rejected.

## Invitations

Organization invitations extend `spec/03-identity-access/16-invitations-and-onboarding.md`:

- an invitation targets an email, an organization, optional workspaces and intended roles,
- acceptance creates the organization membership first, then workspace memberships,
- invitations expire (default 7 days, organization-configurable 1–30 days),
- verified-domain organizations may enable domain auto-join (`13-enterprise-identity-sso-scim.md`).

## Deprovisioning

Extends `spec/03-identity-access/17-deprovisioning-and-access-revocation.md`:

- revoking organization membership revokes all sessions bound to that organization context, all workspace memberships, all role assignments and all shares created by the principal inside the organization,
- historical attribution (created_by, actor_id) is preserved,
- open work reassignment rules are evaluated per workspace before revocation completes; the organization may allow "revoke now, reassign later" with a tracked reassignment queue.

## Identity Attributes

Users keep the attributes in `spec/03-identity-access/01-identity-model.md`. Additionally:

- `primary_organization_id` (nullable) – default landing organization,
- `identity_provider` per linked login (LOCAL, OIDC:<org>, SAML:<org>),
- `mfa_enrolled`, `mfa_methods`.

## Active Organization

A session may hold one active organization at a time. Switching organizations:

- re-evaluates organization status and membership,
- is audited (`identity.organization_switched`),
- clears any cached capability set.

## Events

```text
organization.member.invited
organization.member.joined
organization.member.suspended
organization.member.reactivated
organization.member.revoked
organization.member.kind_changed
```

## Acceptance Criteria

- principal types are defined,
- organization membership fields, states and uniqueness are defined,
- the dependency of workspace membership on organization membership is normative,
- guest and service constraints are defined,
- deprovisioning cascades are defined.
