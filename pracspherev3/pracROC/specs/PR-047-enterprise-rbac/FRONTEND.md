# PR-047-enterprise-rbac — FRONTEND.md

## 1. Purpose

Describes the RBAC administration screens as built in `frontend/src/pages/rbac/`, their routes, the API client
`frontend/src/api/rbac.ts`, and the gap to the mock screens under `specs/mockscreens/23-users-access/`.
Look-and-feel rules are in root `DESIGN.md` and are not restated here.

---

## 2. Routes and sidebar

Routing is hash-based (`frontend/src/App.tsx`, `resolvePage(hash)`; helpers in `frontend/src/app/hashRouter.ts`).

| Hash | Source | Component | State |
|---|---|---|---|
| `#rbac` | `staticRoutes` in `App.tsx` | `RbacDashboardPage` | Wired, read-only |
| `#rbac/permissions` | `staticRoutes` | `PermissionsMatrixPage` | `PendingScreen` placeholder |
| `#rbac/<id>` | `patternRoutes`, `` new RegExp(`^#rbac\/${ID}$`) `` with `ID = '([0-9a-fA-F-]+)'` | `RbacRoleDetailsPage roleId={id}` | Wired, read-only |

`#rbac/permissions` is matched by the static map before the pattern list, and the pattern only accepts hex and
dashes, so the two never collide. Unknown hashes fall back to `DashboardPage`.

Sidebar (`frontend/src/app/navigation.ts`, group `users-access`, label "Users & Access", icon `BadgeCheck`):
`Users #users-access`, `Invite Users #users-access/invite`, **`Roles #rbac`**, **`Permissions Matrix #rbac/permissions`**,
`Teams #users-access/teams`, `Login History #security/login-history`, `Client Portal Users #client-portal`.
Active-state matching (`resolveActiveNav`) uses `matches(hash, target)` = `hash === target || hash.startsWith(target + '/')`
and keeps only the longest matching child, so `#rbac/<id>` selects "Roles" and `#rbac/permissions` selects only
"Permissions Matrix" (its hash is longer than `#rbac`).

---

## 3. Screens

### 3.1 `RbacDashboardPage.tsx` (`#rbac`) — wired

- Data: on mount, `Promise.all([listRbacRoles({ q }), listRbacPermissions(), listRbacPermissionSets()])` into local
  `useState` (no TanStack Query, no `useTenantQuery`; the `useEffect` dependency list is `[]`, so changing tenant does not refetch).
- Renders: breadcrumb text "Users & Access", title "Enterprise RBAC"; four antd `Statistic` cards — Roles, Active Roles
  (`roles.filter(active).length`), Permissions, Permission Sets; an `Input.Search` ("Search role name or code") that
  re-runs `load()` on submit; an antd `Table` (page size 12) with columns Role (name + code as a button that sets
  `window.location.hash = '#rbac/<id>'`), Description, Type (`SYSTEM` / `CUSTOM` tag), Status (`ACTIVE` green / `INACTIVE`).
- Actions: open role only. No Create / Edit / Duplicate role, no Role Type or Status filters.
- States: none — no loading indicator, no empty text beyond antd's default, no error handling (a rejected promise is unhandled).
- Layout: `<main style={{ padding: 24, maxWidth: 1450 }}>` with inline styles; does not use `Page`, `StatCard`, `SectionCard`, `StatusTag`, `FilterBar`.

### 3.2 `RbacRoleDetailsPage.tsx` (`#rbac/<id>`) — wired

- Data: `getRbacRole(roleId)`, `listRbacRolePermissions(roleId)`, `listRbacPermissions()` in one `useEffect` keyed on `roleId`; permissions are mapped by id to resolve code/name for each grant.
- Renders: breadcrumb "Users & Access / RBAC Role", title = `role_name`, tags for `role_code` (blue), `SYSTEM`/`CUSTOM`, `ACTIVE`/`INACTIVE`;
  "Role Details" `Descriptions` (Description, Notes); "Permission Grants" `Table` (page size 12) with Permission (code), Name, Scope (`scope_type`), Scope Ref, Conditions (`conditions_json`).
- Actions: none (no grant, revoke, edit, deactivate).
- States: `Loading role...` text until `role` resolves; a 404 leaves the page on that text forever (no error state).
- Layout: `maxWidth: 1400`, inline styles, raw antd.

### 3.3 `PermissionsMatrixPage.tsx` (`#rbac/permissions`) — placeholder

```tsx
import { PendingScreen } from '../../components/ui'
export default function PermissionsMatrixPage() {
  return <PendingScreen title="Permissions Matrix" />
}
```

Renders `Page` → `SectionCard` → antd `Empty` with "This screen is not available yet." The backend read model it
needs, `GET /api/v1/rbac/matrix` (`RbacMatrixRead`), already exists; the API client has no function for it.

---

## 4. API client (`frontend/src/api/rbac.ts`)

Types: `RbacPermission`, `RbacRole`, `RbacPermissionSet`, `RbacRolePermission`, `RbacEffectivePermission` — field for field
the `*Read` schemas in `backend/app/schemas/rbac.py`. No `RbacMatrixRead`, `RbacMembershipRole` or `RbacHistory` type.

| Function | Request | Used by |
|---|---|---|
| `listRbacPermissions(params?)` | `GET /api/v1/rbac/permissions` (`q`, `module_code`, `active`) | both wired pages |
| `listRbacRoles(params?)` | `GET /api/v1/rbac/roles` (`q`, `active`) | dashboard |
| `getRbacRole(roleId)` | `GET /api/v1/rbac/roles/{id}` | details |
| `listRbacRolePermissions(roleId)` | `GET /api/v1/rbac/roles/{id}/permissions` | details |
| `listRbacPermissionSets()` | `GET /api/v1/rbac/permission-sets` | dashboard |
| `listEffectivePermissions()` | `GET /api/v1/rbac/effective-permissions` | nobody (exported, unused) |

Transport: shared axios `apiClient` (`frontend/src/api/client.ts`) adds `Authorization` and `X-Tenant-ID` from
`tenantStore.activeTenant.id`, and refreshes on 401. No create / patch / delete / grant / revoke / assign / history / matrix calls exist.

---

## 5. State and caching

Both wired pages hold server data in component `useState`; nothing is cached across navigations and nothing is keyed by
tenant. Target: `useTenantQuery(['rbac','roles', q], …)` so switching organisation invalidates the view, plus
`useMutation` with query invalidation for grant/revoke — Planned.

---

## 6. Loading, empty and error states as built

| Page | Loading | Empty | Error |
|---|---|---|---|
| Dashboard | none | antd Table default | none |
| Role details | "Loading role..." text | Table default | none (stays on loading text) |
| Permissions Matrix | n/a | `PendingScreen` | n/a |

`docs/audits/pr058-frontend-ux-accessibility.md` records LOW LOADING_STATE / ERROR_STATE / RESPONSIVE / RAW_IDENTIFIER
findings for these two files. Target: wrap each data block in `QueryState` and use `StatusTag` tones — Planned.

---

## 7. Permission-aware UI

None. `frontend/src/app/permissions.ts` exports an empty `permissions` object; the pages do not call
`listEffectivePermissions` and do not vary by `membership_role`. Since the pages are read-only this has no effect today;
once Create/Grant/Revoke actions exist they must be hidden or disabled for `member`s and for system roles when
`can_edit_system_roles` is false — Planned.

---

## 8. Mock screens and prompts

| Mock | Prompt | Required by prompt | Built |
|---|---|---|---|
| `specs/mockscreens/23-users-access/23.4 roles.png` | `specs/mockscreens/prompts/23-users-access/roles.md` | columns role name, description, number of users, number of permissions, role type, tenant scope, last modified, status; filters Role Type, Status; actions Create / Open / Duplicate / Edit Role; cards Roles, Custom Roles, Users Assigned | name, description, type, status columns; search; Open only; cards Roles, Active Roles, Permissions, Permission Sets. User and permission counts exist in `GET /rbac/matrix` (`member_count`, `permission_count`) but the page calls `GET /rbac/roles` |
| `specs/mockscreens/23-users-access/23.3 permissions-matrix.png` | `specs/mockscreens/prompts/23-users-access/permissions-matrix.md` | permissions grouped by module × roles as columns; capability cells; Allowed / Denied / Inherited; filters Module, Permission Type; actions Save Permissions, Reset Changes, Copy Role Permissions; cards Roles, Permission Groups, Modified Permissions | nothing (`PendingScreen`) |

There is no mock for the role-details page; it should follow the entity detail pattern in `DESIGN.md`.

---

## 9. Design-system usage

Built pages import only antd (`Card`, `Statistic`, `Table`, `Tag`, `Typography`, `Descriptions`, `Input.Search`) and use
inline `style` props; they do not use the `pr-*` classes from `frontend/src/styles/global.css` or the primitives in
`frontend/src/components/ui/` (`Page`, `StatCard`/`StatGrid`, `SectionCard`, `StatusTag`, `FilterBar`, `KeyValueGrid`, `QueryState`).
Only the placeholder page goes through `Page`/`SectionCard`. Target: rebuild both pages on the primitives — Planned.

---

## 10. Accessibility and responsive notes

- Role name is a native `<button>` styled as text (keyboard reachable; no visible focus style beyond the browser default).
- Stat cards use `Space wrap`, so they reflow; the antd tables have no `scroll={{ x }}` and will overflow below ~900 px.
- `maxWidth` 1450 / 1400 with `padding: 24` leaves no 16 px mobile gutter rule; the `Page` primitive handles this.
- Tags carry text (`ACTIVE`, `SYSTEM`) so colour is not the only signal.

---

## 11. Gaps against target

1. Permissions Matrix is a placeholder; needs `getRbacMatrix()`, a module × role grid, optimistic cell toggles calling grant / revoke, Save / Reset / Copy Role Permissions.
2. No create / edit / duplicate / deactivate role, no grant / revoke, no membership-role assignment UI, no history view.
3. No tenant-keyed caching; no loading / error states; no `QueryState`.
4. No permission-aware rendering; `can_edit_system_roles` from the matrix is unused.
5. Pages bypass the design system primitives.
6. No frontend tests for the three pages (`frontend/src/App.test.tsx` has no RBAC case; `frontend/e2e/` has only `pr053-*` specs).
