# PW-031 — Enterprise Tenancy Foundation (ENT-1)

Status: Complete
Date: 2026-09-27
Source: SPEC-031 / ENT-1

## Implemented

- Organization tenant model and organization membership model.
- Individual organization provisioning for newly created users.
- Primary organization on the user identity.
- Organization-scoped workspaces.
- Per-organization workspace slug uniqueness.
- Organization list API for the authenticated principal.
- Request tenant context with organization/workspace/principal context variables.
- PostgreSQL transaction-local tenant context plumbing.
- Alembic migration `20260927_0027`.
- Deterministic backfill of one Individual organization per existing user.
- Existing workspaces backfilled to the owner's primary organization.
- Workspace `organization_id` changed to NOT NULL after backfill.
- Organization security-policy, entitlement and setting foundation tables.
- Tests and structural verification.

## API

- `GET /api/v1/identity/organizations`
- Existing workspace responses now include `organization_id`.

## Migration Safety

The migration creates organization records first, backfills users and workspaces while `workspace.organization_id` is nullable, then enforces NOT NULL and tenant-aware uniqueness.

## Deferred to later enterprise batches

- generalized role assignments and ordered policy engine (ENT-2),
- organization scoping across all domain tables and RLS rollout (ENT-3),
- SSO/SCIM/service identities/lifecycle/entitlement administration (ENT-4).
