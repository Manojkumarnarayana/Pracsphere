# Workspace Membership

## Purpose

Workspace membership controls participation within a workspace.

## Membership Fields

A workspace membership includes:

- id
- organization_id (must equal the workspace's organization)
- workspace_id
- user_id
- status
- default_role_id
- joined_at
- invited_at
- invited_by
- suspended_at
- left_at

## Membership States

Potential states:

- invited
- active
- suspended
- removed

## Organization Prerequisite

A workspace membership requires an ACTIVE membership in the workspace's organization. Suspending or revoking the organization membership suspends every workspace membership beneath it (`spec/25-enterprise-tenancy-rbac/04-organization-membership-and-identity.md`).

## Workspace Access

A user must normally have an active membership or explicit external access to enter a workspace.

## Personal Workspace

A Personal workspace may be privately owned by one user and may support explicit sharing later.

## Office Workspace

Office commonly supports multi-user membership, teams and role-based access.

## Sensitive Workspaces

Health, Finance, Banking and Legal may apply stricter default membership/visibility rules.
