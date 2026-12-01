# Tenant Scoping & Authorization Developer Guide

Purpose: how to write routes, services and repositories that are tenant-safe today and remain correct when the organization layer lands.
Audience: backend developers.
Related specs: `spec/25-enterprise-tenancy-rbac/05-tenant-context-resolution.md`, `06-tenant-isolation-architecture.md`, `08-permission-registry-and-naming.md`, `10-authorization-policy-and-precedence.md`.
Related docs: `22-authorization-testing-guide.md`, `15-sqlalchemy-repository-guide.md`, `21-secure-coding-guide.md`.
Last reviewed: 2026-09-26.

## Rules That Apply Now

1. **Every workspace route authorizes first.** Use `require_workspace_permission("<key>")` or `AuthorizationService.require(user_id, workspace_id, "<key>")` before touching data.

```python
from app.modules.identity_access.permissions import require_workspace_permission

@router.get("/workspaces/{workspace_id}/projects")
async def list_projects(
    context: Annotated[AuthorizationContext, Depends(require_workspace_permission("office.project.read"))],
    session: Annotated[AsyncSession, Depends(get_db_session)],
):
    return await OfficeCoreService(session).list_projects(context.workspace_id)
```

2. **Permission keys come from the registry** (`identity_access/constants.py::DEFAULT_PERMISSIONS`). Never invent a key inline; add it to the registry, the owning spec's permissions file and the role bundles.

3. **Repositories filter by `workspace_id` on every statement**, including updates/deletes, and take the id from the authorization context, never from the request body.

```python
stmt = select(Project).where(Project.workspace_id == workspace_id, Project.id == project_id)
```

4. **Bulk operations validate every id** belongs to the context workspace before mutating; reject the whole batch otherwise.

5. **Cross-record links re-check the target.** Reading or linking to another record requires the target's permission; relationship rows never grant access.

6. **Background jobs receive `workspace_id` (and soon `organization_id`) in the payload** and call domain services, never raw SQL.

7. **Not found vs forbidden**: sensitive workspace types return 404 for foreign ids; others 403. Use `AppError` codes from `spec/19-api-contracts/09-error-problem-details.md`.

## Writing Forward-Compatible Code

When ENT-1/ENT-3 land, `organization_id` becomes mandatory. To avoid rework:

- keep all scoping in repositories (one place to add `organization_id`),
- take scope ids from `AuthorizationContext`, so adding `organization_id` to the context is a single change,
- name new tables with a `workspace_id` column and leave room for `organization_id` (do not encode tenancy in composite natural keys),
- put per-tenant configuration behind a settings accessor rather than constants,
- namespace Redis keys as `ws:{workspace_id}:...` now; they become `org:{organization_id}:ws:{workspace_id}:...`.

## Target Pattern (after ENT-1)

```python
@router.get("/workspaces/{workspace_id}/projects")
async def list_projects(
    ctx: Annotated[TenantContext, Depends(require_permission("office.project.read"))],
    repo: Annotated[ProjectRepository, Depends()],
):
    # repo is a TenantScopedRepository: organization_id/workspace_id are applied automatically
    return await repo.list(visibility=ctx.visibility_predicate())
```

The session factory issues `SET LOCAL app.organization_id` so RLS enforces the same boundary underneath.

## Tests Every Endpoint Needs

From `22-authorization-testing-guide.md`, plus for organization scoping (once available):

- same role, different organization → denied,
- body `organization_id`/`workspace_id` spoof → 422,
- worker job for organization A executed with context B → rejected,
- RLS: fresh transaction without context returns zero rows.

## Lint / CI (planned)

A CI check flags `select(<TenantModel>)` without a `workspace_id`/`organization_id` predicate inside `app/modules/**` (excluding identity bootstrap and platform modules), and fails when a route's required permission is missing from the registry.
