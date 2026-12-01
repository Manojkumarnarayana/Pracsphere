# DOC-031 — Enterprise Multi-Tenancy & RBAC Documentation

Status: Approved (created 2026-09-26 by the spec/docs enterprise audit; approved together with SPEC-031 on 2026-09-26).

All pages distinguish target architecture (specified) from implemented behaviour (PW-003/PW-004 workspace-level identity) per `docs/README.md`.

Canonical files:

- `docs/architecture/90-multi-tenancy-architecture.md`
- `docs/architecture/91-authorization-rbac-architecture.md`
- `docs/architecture/92-enterprise-deployment-topologies.md`
- `docs/security/90-tenant-isolation-controls.md`
- `docs/admin/90-organization-administration.md`
- `docs/api/90-organizations-and-rbac-api.md`
- `docs/developer/90-tenant-scoping-and-authorization-guide.md`
- `docs/release/90-spec-docs-enterprise-audit-2026-09-26.md`

Amended files:

- `docs/README.md`
- `docs/navigation-index.md`
- `docs/architecture/11-identity-and-access-architecture.md`
- `docs/architecture/41-security-architecture.md`
- `docs/auth/03-roles-and-permissions.md`
- `docs/auth/04-workspace-membership.md`
- `docs/implementation/00-implementation-status.md`
- `docs/release/01-specification-closure-report.md`
- `docs/backend/README.md` (new index for a previously empty, referenced directory)
- `docs/deployment/README.md` (new index for a previously empty, referenced directory)
- `docs/admin/README.md`, `docs/user-guide/README.md`, `docs/getting-started/README.md` (placeholders replaced with indexes)
- `docs/database/03-migration-strategy.md` (stale "planned" wording)
- Implementation-status banners (feature described before its backend exists): `docs/user-guide/global/04-notifications.md`, `06-automations.md`, `07-reports.md`, `08-dashboards.md`, `10-documents-and-files.md`, `11-document-versions-sharing.md`, `docs/operations/08-reporting-operations-runbook.md`, `12-document-storage-operations-runbook.md`, `docs/admin/26-notification-automation-administration.md`, `30-files-storage-platform-controls.md`

Renamed (pure renames to resolve duplicate numeric prefixes; hand-authored pages live in the reserved 90–99 range, see `docs/documentation-standards.md`) in `docs/developer/`: 22-relationship-service-guide → `91-…`, 23-search-indexing-and-command-guide → `92-…`; in `docs/operations/`: 14-office-sla… → `90-…`, 15-office-automation… → `91-…`, 16-personal-recurring… → `92-…`, 17-health-medical-data… → `93-…`, 18-finance-data-integrity… → `94-…`, 19-banking-import-reconciliation… → `95-…`, 20-legal-deadline-filing-evidence… → `96-…`.
