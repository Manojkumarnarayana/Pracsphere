# SPEC-031 — Enterprise Multi-Tenancy & RBAC Architecture

Status: Approved (created 2026-09-26 by the spec/docs enterprise audit; all decisions approved by the product owner on 2026-09-26).

Closes the multi-tenancy open question in `spec/00-foundation/12-open-questions.md` and the deferred authorization precedence model in `spec/03-identity-access/14-permission-inheritance-and-overrides.md`.

Canonical files:

- `spec/25-enterprise-tenancy-rbac/01-enterprise-tenancy-rbac-overview.md`
- `spec/25-enterprise-tenancy-rbac/02-tenancy-model-decision.md`
- `spec/25-enterprise-tenancy-rbac/03-organization-model.md`
- `spec/25-enterprise-tenancy-rbac/04-organization-membership-and-identity.md`
- `spec/25-enterprise-tenancy-rbac/05-tenant-context-resolution.md`
- `spec/25-enterprise-tenancy-rbac/06-tenant-isolation-architecture.md`
- `spec/25-enterprise-tenancy-rbac/07-rbac-model.md`
- `spec/25-enterprise-tenancy-rbac/08-permission-registry-and-naming.md`
- `spec/25-enterprise-tenancy-rbac/09-system-role-catalog.md`
- `spec/25-enterprise-tenancy-rbac/10-authorization-policy-and-precedence.md`
- `spec/25-enterprise-tenancy-rbac/11-scope-conditions-and-record-policies.md`
- `spec/25-enterprise-tenancy-rbac/12-delegated-administration-and-separation-of-duties.md`
- `spec/25-enterprise-tenancy-rbac/13-enterprise-identity-sso-scim.md`
- `spec/25-enterprise-tenancy-rbac/14-organization-security-policies.md`
- `spec/25-enterprise-tenancy-rbac/15-tenant-lifecycle.md`
- `spec/25-enterprise-tenancy-rbac/16-tenant-configuration-entitlements-and-quotas.md`
- `spec/25-enterprise-tenancy-rbac/17-tenant-observability-audit-and-compliance.md`
- `spec/25-enterprise-tenancy-rbac/18-tenancy-rbac-api-requirements.md`
- `spec/25-enterprise-tenancy-rbac/19-tenancy-rbac-database-requirements.md`
- `spec/25-enterprise-tenancy-rbac/20-migration-from-workspace-only-implementation.md`
- `spec/25-enterprise-tenancy-rbac/21-enterprise-tenancy-rbac-acceptance-criteria.md`

Amended files:

- `spec/00-foundation/04-product-terminology.md`
- `spec/00-foundation/06-workspace-model.md`
- `spec/00-foundation/11-spec-status-index.md`
- `spec/00-foundation/12-open-questions.md`
- `spec/00-foundation/13-specification-closure-status.md`
- `spec/02-data-model/01-data-model-principles.md`
- `spec/02-data-model/06-workspace-and-scope-fields.md`
- `spec/03-identity-access/05-role-model.md`
- `spec/03-identity-access/06-permission-model.md`
- `spec/03-identity-access/07-access-scope-model.md`
- `spec/03-identity-access/08-workspace-membership.md`
- `spec/03-identity-access/13-authorization-decision-flow.md`
- `spec/03-identity-access/14-permission-inheritance-and-overrides.md`
- `spec/03-identity-access/20-identity-access-acceptance-criteria.md`
- `spec/19-api-contracts/17-request-context.md`
- `spec/19-api-contracts/18-workspace-and-tenant-context.md`
- `spec/20-database-architecture/06-tenancy-workspace-scoping.md`
- `spec/20-database-architecture/33-row-level-security-position.md`
- `spec/22-security-privacy-audit-compliance/08-tenant-isolation.md`
- `spec/24-final-acceptance-release-closure/06-identity-access-gate.md`

Implementation batches proposed (labels only; PW numbers assigned when scheduled): ENT-1 (organizations), ENT-2 (RBAC generalization), ENT-3 (domain scoping + RLS), ENT-4 (enterprise identity, policy, lifecycle). See `spec/25-enterprise-tenancy-rbac/20-migration-from-workspace-only-implementation.md`.
