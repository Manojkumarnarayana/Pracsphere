# Spec & Docs Enterprise Audit — 2026-09-26

Purpose: record the audit of `spec/` (750 files) and `docs/` (414 files) against enterprise, multi-tenancy, RBAC and architecture-definition expectations, what was changed, and what still needs a decision or follow-up.
Audience: product owner, architects, security reviewers, implementation leads.
Related: `spec/batches/SPEC-031-enterprise-tenancy-rbac.md`, `docs/batches/DOC-031-enterprise-tenancy-rbac.md`.

## Verdict

| Dimension | Before | After this audit |
|---|---|---|
| Multi-tenancy | Open question; no Organization entity; "tenant" only as a "potential" scope | Defined: Organization = tenant, workspaces tenant-scoped, isolation architecture, lifecycle, migration path (SPEC-031) |
| RBAC | Principles only; precedence deferred; no role catalog; key naming conflicted with code | Formal model, registry + naming rule, system role catalog, ordered policy engine, scope conditions, delegation/SoD (SPEC-031) |
| Enterprise identity & governance | Unspecified (SSO/SCIM/policies/entitlements/audit export) | Specified per organization (SPEC-031 files 13–17) |
| Architecture definition | Stack + Router→Service→Repository; no tenancy/authorization architecture in docs | Added tenancy, authorization and deployment-topology architecture pages with explicit implementation status (DOC-031) |
| Spec/docs hygiene | Status ledger inconsistent; stray empty dirs; duplicate numbering; empty referenced dirs | Fixed (see Changes) |
| Code | Workspace-only tenancy (PW-003) | Unchanged; gap recorded, ENT-1 … ENT-4 proposed |

Status of the new material is **Approved**: all decisions listed below were approved by the product owner on 2026-09-26 (governance: `spec/00-foundation/10-specification-governance.md`). Implementation batches ENT-1 … ENT-4 may now be generated.

## Method

- read all foundation, identity/access, API-context, database-tenancy, security-isolation and release-gate specs, plus the docs architecture/auth/security/admin/api pages and DOC/SPEC batch evidence,
- grepped every file for tenancy/organization/RBAC/RLS terms and permission-key shapes,
- compared the specs with the implemented backend (`backend/app/modules/identity_access/`, migrations 0001–0020),
- ran an automated structural sweep (batch path integrity, numbering collisions, empty/referenced directories, placeholder text, encoding).

## Findings

Severity: Critical = blocks enterprise use; High = must be defined before implementation continues; Medium = should be fixed this cycle; Low = hygiene.

### F1 — Multi-tenancy was undefined (Critical) — fixed

`spec/00-foundation/12-open-questions.md` still asked "single-organization, multi-organization or both? workspaces tenant-scoped or user-scoped?". No spec defined an organization entity; "organization/tenant" appeared only as a *potential* scope in SPEC-003/004/026. The backend has no organizations table — workspaces are owned by a user (`workspaces.owner_user_id`) and slugs are globally unique. Yet SPEC-028/029/030 already demanded "tenant isolation" tests and made cross-tenant exposure a launch blocker — an untestable requirement without a definition of tenant.

Fix: `spec/25-enterprise-tenancy-rbac/02-tenancy-model-decision.md` (ADR-TEN-001) — Organization = tenant, every workspace belongs to one organization, individuals get an auto-provisioned Individual organization, one code path for SaaS and dedicated deployments. Files 03–06 define the entity, membership, context resolution and six-layer isolation. Open question closed.

### F2 — RBAC defined only as principles (High) — fixed

`14-permission-inheritance-and-overrides.md` said "a deterministic precedence model must be documented before implementation" — but PW-003 already implemented authorization. No system role catalog existed beyond three example workspace roles; no scope-condition semantics; no assignment entity above workspace; no no-escalation or separation-of-duties rules; no explainability contract.

Fix: files 07 (model + invariants), 09 (role catalog for platform/organization/workspace/team), 10 (ordered 10-step algorithm, precedence, collection predicate, `/authz/explain`, caching), 11 (scope conditions, classification, restrictions, sensitive-domain defaults), 12 (delegation, SoD, four-eyes, access reviews). SPEC-004 files 05/06/07/08/13/14/20 amended to reference them.

### F3 — Permission key shape conflicted between spec and code (High) — fixed

Domain specs list short keys (`project.read`, `appointment.read`); the backend registry uses namespaced keys (`office.project.read`, `health.appointment.read`, 300+ keys across 15 namespaces). `permission_granted()` also honours `*` and `<resource>.*` wildcards that no spec mentioned.

Fix: `08-permission-registry-and-naming.md` makes `<namespace>.<resource>.<action>` canonical, defines the short-form → namespaced reconciliation table per spec area, restricts wildcards to system roles, and sets registry/CI/export governance. `spec/03-identity-access/06-permission-model.md` updated. Follow-up: rewrite the ~30 domain `*-permissions*.md` files to canonical keys when each area is next amended (not done here to avoid touching 700 files without review).

### F4 — No tenancy or authorization architecture in docs (High) — fixed

`docs/architecture/` (64 pages) had one line "Tenant / Workspace Isolation" in the security diagram and nothing on request-context resolution, isolation layers, database roles, deployment topologies or the authorization engine.

Fix: `docs/architecture/90-multi-tenancy-architecture.md`, `91-authorization-rbac-architecture.md`, `92-enterprise-deployment-topologies.md`, `docs/security/90-tenant-isolation-controls.md`, `docs/admin/90-organization-administration.md`, `docs/api/90-organizations-and-rbac-api.md`, `docs/developer/90-tenant-scoping-and-authorization-guide.md`. Every page separates *implemented today* from *planned*.

### F5 — Enterprise capabilities unspecified (High) — fixed

No spec covered SSO/SAML, verified domains, SCIM, per-organization MFA/session policy, service accounts, support access with customer consent, break-glass, tenant lifecycle (read-only/suspend/export/purge), entitlements, quotas/noisy-neighbour protection, organization-scoped audit export or evidence packs.

Fix: files 13–17.

### F6 — Row Level Security deferred while isolation was mandatory (Medium) — fixed

`spec/20-database-architecture/33-row-level-security-position.md` said RLS "may be adopted later". For a pooled multi-tenant database this leaves a single-bug-to-breach path. Rewritten: RLS adopted on every tenant-scoped table with policy template, database roles, transaction-local `SET LOCAL`, pooling and migration-test rules. `spec/20-database-architecture/06-tenancy-workspace-scoping.md` and `spec/22-security-privacy-audit-compliance/08-tenant-isolation.md` aligned.

### F7 — Implementation gap (Medium) — documented, not coded

The backend is workspace-only: `RoleScope` = {SYSTEM, WORKSPACE}; `membership_roles` is the only assignment path; no organization_id anywhere; no RLS; request context carries only request/correlation ids. `20-migration-from-workspace-only-implementation.md` stages the change as ENT-1 (organizations + backfill), ENT-2 (RBAC generalization), ENT-3 (domain scoping + RLS + subsystem scoping), ENT-4 (enterprise identity, policy, lifecycle). `docs/implementation/00-implementation-status.md` lists them as Proposed (labels are non-numeric because the generator consumed PW-024 for event workflows the same evening).

### F8 — Status ledger inconsistencies (Low) — fixed

`11-spec-status-index.md` marked SPEC-027 "Pending" although `spec/21-files-documents-storage/` (37 files) and `spec/batches/SPEC-027-files-documents-storage.md` exist and `13-specification-closure-status.md` marks it Complete; the file also ended with ~30 blank lines. Rewritten with SPEC-031 row, status meanings and a pointer to code status.

### F9 — Sixteen empty legacy directories under `spec/` (Low) — removed

`spec/api`, `spec/office`, `spec/personal`, `spec/platform`, `spec/security`, … were empty scaffolding from an earlier layout; nothing referenced them.

### F10 — Duplicate numeric prefixes in docs (Low) — renumbered

`docs/developer/22-*` and `23-*` each had two files; `docs/operations/14-*` … `20-*` each had two. The PW-era files that no batch/index referenced were moved into the reserved hand-authored range (developer 91–92, operations 90–96) as pure renames; DOC-batch-referenced files kept their numbers.

Root cause: the PW generator (`scripts/scripts.ps1`) numbers pages from its own counter without scanning the directory, so collisions recur — the ENT-1 commit later the same evening created two more (`docs/architecture/65-event-workflow-implementation-architecture.md` vs this audit's `90-multi-tenancy-architecture.md`, and `docs/developer/24-domain-events-and-automation-guide.md` vs `24-production-readiness-engineering-guide.md`). Rule adopted: hand-authored pages use 90–99 in every docs subdirectory (`docs/documentation-standards.md`), and the audit's pages were moved there. The generator-created `developer/24-` collision is left for the generator owner (follow-up).

### F11 — `docs/backend/` and `docs/deployment/` empty but referenced (Low) — fixed

Referenced by `docs/README.md`, `audience-map.md`, `navigation-index.md`. Added index READMEs pointing to the existing pages; `docs/README.md` area list corrected to match the real tree.

### F12 — "tenant" ambiguity (Low) — fixed

Assets & Property uses "tenant" for property occupants. Terminology now defines Organization (Tenant) and requires "occupant/lessee" in that domain where ambiguous.

### F13 — No per-file status metadata (Low) — partially addressed

Governance requires a status per spec, but none of the 750 spec files carry one; status lives only in the area index. All SPEC-031 files and amended ledgers carry `Status:` lines. Suggested: add a `Status:` line to each area's `01-*overview*.md` in a follow-up.

## Changes Made

- **New spec area** `spec/25-enterprise-tenancy-rbac/` (21 files) + `spec/batches/SPEC-031-enterprise-tenancy-rbac.md`.
- **Amended specs (20):** listed in the SPEC-031 batch file — foundation terminology/workspace model/open questions/status ledgers, data-model tenancy fields, identity role/permission/scope/membership/decision-flow/precedence/acceptance, API request & tenant context, database tenancy & RLS, security tenant isolation, identity release gate.
- **New docs (10):** architecture 90–92, security 90, admin 90, api 90, developer 90, backend/README, deployment/README, this report + `docs/batches/DOC-031-enterprise-tenancy-rbac.md`.
- **Amended docs (22):** README, navigation-index, architecture 11 & 41, auth 03 & 04, implementation status, closure report, database/03 migration strategy, admin/user-guide/getting-started READMEs, and implementation-status banners on the ten pages in F14.
- **Hygiene:** 16 empty spec dirs removed; 9 docs files renumbered (pure renames); all touched files kept in the repo's UTF-8 BOM + CRLF convention.
- **No code changes.**

## Decisions (approved 2026-09-26)

1. Organization is the tenant; workspaces are tenant-scoped (ADR-TEN-001).
2. Individuals receive an auto-provisioned Individual organization (one model for consumers and enterprises).
3. Row Level Security is adopted on all tenant-scoped tables (pooled model baseline; dedicated deployments allowed).
4. Role scope types PLATFORM / ORGANIZATION / WORKSPACE / TEAM and the system role keys in `09-system-role-catalog.md`.
5. Canonical permission key format and the short-form reconciliation rule.
6. Separation-of-duties and four-eyes defaults on for ENTERPRISE organizations.
7. Implementation sequencing ENT-1 … ENT-4.

## Suggested Follow-Ups (not done)

- Rewrite domain permission files to canonical keys and add the `restricted.read` / `classification.manage` / `restriction.manage` keys per sensitive domain.
- Generate ENT-1 (organizations + backfill) from SPEC-031 files 03–05, 19, 20.
- Add a CI check for batch-file path integrity and duplicate numbering in `spec/` and `docs/` (the checks used in this audit are trivial to script).
- Add `Status:` lines to each spec area overview.
- Rename `asset.tenancy.*` permissions/tables to `asset.lease.*` to remove the tenant/tenancy collision with SaaS tenancy.
- Make `scripts/scripts.ps1` allocate the next free number per docs directory (or respect the 90–99 reservation) and resolve the `docs/developer/24-` collision it created.
- Add the 61 unbatched PW-era docs pages to DOC batch evidence or an implementation index.
- Record ADRs in a dedicated `spec/adr/` directory; ADR-TEN-001 is currently embedded in `02-tenancy-model-decision.md`.

### F14 — Docs described unbuilt features as working (Medium) — fixed

`backend/app/modules/files`, `documents` and `notifications` are 11 empty `.py` files each; `automation`, `workers` and `integrations` are empty; there is no reporting/dashboard module. Yet ten pages described those features in present tense with no status: `docs/user-guide/global/04, 06, 07, 08, 10, 11`, `docs/operations/08, 12`, `docs/admin/26, 30`. This breaks `docs/README.md` ("never silently claim planned behavior is implemented"). Fix: each page now opens with an implementation-status banner pointing at the owning spec area and the implementation ledger. Later the same evening ENT-1 (`da4eb6bd`) implemented the event/outbox/scheduler/notification-delivery/automation-rule infrastructure in `backend/app/modules/event_workflows`; the three notification/automation banners were updated to say so, while `modules/notifications`, `modules/files`, `modules/documents`, `automation/` and `workers/` remain scaffolds and no reporting module exists. Also fixed the stale "Alembic is the planned migration system" in `docs/database/03-migration-strategy.md` (migrations 0001–0020 exist).

### F15 — Placeholder index pages (Low) — fixed

`docs/admin/README.md` ("will contain guidance for", 34 pages exist), `docs/user-guide/README.md` ("will document", 128 pages exist) and `docs/getting-started/README.md` ("created in later batches", never was) replaced with real indexes/pointers.

### F16 — Status index used a non-governance value (Low) — fixed

"Implemented in specification" is not one of the values in `10-specification-governance.md`. The index now uses *Approved* for the closed baseline and *Review* for SPEC-031, with a note that code progress is tracked in `docs/implementation/`.

## Appendix — Automated Structural Sweep

Run over the committed tree (HEAD) during the audit; items marked *fixed* were resolved in this change set.

| Check | Result |
|---|---|
| Batch-file path integrity | 1,042 distinct backtick paths across 61 batch files; **none missing**. |
| Files not listed by any batch | 61: all 24 `docs/implementation/*`, `docs/architecture/47–64`, 12 domain runbooks in `docs/operations`, `docs/security/15–17`, `docs/release/04`, `spec/00-foundation/13`. Informational — these are PW-era pages; consider adding them to a DOC batch or an implementation index. |
| Markdown `](...)` links | none in the tree; navigation is by backtick paths, all of which resolve. |
| Duplicate numeric prefixes | 9 collisions (`docs/developer` 22, 23; `docs/operations` 14–20) — *fixed by renumbering into 90–99*. None in `spec/`. One new generator-created collision (`docs/developer/24-`) after ENT-1 — see F10. |
| Empty referenced directories | `docs/backend/`, `docs/deployment/` — *fixed with index READMEs*. 16 empty legacy `spec/*` dirs — *removed*. |
| Index coverage | `auth/`, `batches/`, `developer/`, `implementation/`, `release/`, `security/` were not mentioned in `docs/README.md` — *fixed*. |
| Permission keys in spec | 368 distinct keys, **all 2-segment**; backend uses 308 distinct **3-segment** keys; only 64 spec keys match a backend key after prefixing. 32 short keys are ambiguous across areas (`document.share` in 03/05/21, `task.read` in 03/05, `report.*` in 05/18, `reminder.*` in 06/17). *Addressed by the canonical format + reconciliation rule (F3); per-file rewrite is a follow-up.* |
| Permission files with prose only | `spec/01-shell-navigation/11`, `spec/03-identity-access/14`, `spec/16-search-command-discovery/07, 13`, plus 15 files with a Permissions heading and no keys. Follow-up when those areas are amended. |
| Tenancy coverage by area | 10 areas had zero tenant/organization mentions (01, 04, 08, 09, 11, 13, 14, 15, 18) and 5 more only in a non-SaaS sense. Expected: tenancy is cross-cutting and now defined centrally in SPEC-031; domain specs inherit `organization_id` via SPEC-003. |
| Backend tenancy fields | 0 occurrences of `tenant_id`/`organization_id` in `backend/app` — matches F7. |
| Spelling | organisation/organization 8:43 in spec, licence/license 2:21; "organize" consistent. Low priority; SPEC-031 uses "organization". |
| "tenant" as property occupant | `spec/12-assets-property/13-tenancy-and-lease-references.md`, backend keys `asset.tenancy.read/manage`, table `asset_tenancy_lease_references`. Terminology now disambiguates (F12); recommend renaming to `asset.lease.*` in a future assets batch. |
| Governance status per file | 0 of 719 baseline spec files carry a spec `Status:` (64 `## Status` headings are record lifecycles). SPEC-031 files do. Follow-up (F13). |
| Placeholder / mojibake / tables | no TBD/FIXME/lorem; no mojibake; all 20 tables well-formed. |
| Small files | 51 `docs/user-guide` pages under 300 bytes (smallest 210 B). Thin but not empty; consider expanding when features ship. |
| Trailing blank lines | only `spec/00-foundation/11-spec-status-index.md` (31) — *fixed*. |
| Encoding | files written during the audit were normalized back to UTF-8 BOM + CRLF (`git config core.autocrlf=true`; blobs are LF). |
| Out of scope, noted | `spec/batches/PW-001-foundation-initialization.md` is an implementation batch in the spec batches folder (excluded from the 30/30 count); `backend/app/main.py.pre-pw002.bak` is committed; stray `AGENTmd` (no dot) at the repo root next to `AGENT.md`; `docs/user-guide/global/` and `global-productivity/` both have a notifications page. |
