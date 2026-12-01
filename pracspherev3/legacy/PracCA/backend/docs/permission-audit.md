# Permission Audit Report

> Updated: 2026-06-30 · Pracsphere CRM RBAC + license enforcement  
> Source: `backend/internal/*/routes.go`, `backend/routes/routes.go`, migrations `060`, `076`, `086`, `108`–`115`, `171`  
> API overview: [`api-overview.md`](api-overview.md)

## Summary

| Auth layer | Approx. routes | Notes |
|------------|----------------|-------|
| **Public** | 6 | Health, staff auth, portal login |
| **Portal JWT** | 36+ | Client portal — separate auth domain |
| **Localhost / cockpit / system** | 46 | Bootstrap routes unchanged |
| **`permpkg.Protect`** | ~280+ | Org-scoped JWT + permission key |
| **`permpkg.ProtectAny`** | 15+ | Any-of permission (portal staff, billing exports, audit logs, HRMS punch) |
| **`permpkg.ProtectAnyInUserOrgs`** | 7 | Global routes without orgId (master-data, integration status) |
| **`permpkg.RequireOrgMember`** | 6+ | Org membership only (notifications inbox, deadlines*) |
| **`licensing.Protect` / `ProtectAny`** | HRMS, billing, AI routes | RBAC **then** license module check (fail closed) |
| **JWT-only (intentional)** | ~12 | Self-service, auth profile, shortcut bindings |

\* `deadlines` uses `RequireOrgMember` at the route layer and **filters rows by module permission** in the service (`tasks.view`, `compliance.view`, etc.).

### Security model

- **Empty `orgId` in path** → owner bypass for permission middleware only (bootstrap `POST /api/organisations`).
- **Org set + user not active member** → **403 Forbidden**.
- **`GET /api/organisations`** → permission check uses empty-orgId bypass, but **handler filters to user's active memberships**.
- **Owner role** bypasses all permission checks via `HasPermission`. **Admin** uses `role_permissions` matrix (all keys except `organisations.delete`).
- **License enforcement** (`internal/licensing`) is **separate** from RBAC: `licensing.Protect(perm, moduleKey, handler)` requires both.

---

## 2026-06-30 re-audit — registered org CRM routes

Full scan of all `internal/*/routes.go` files registered in `routes.SetupRoutes()`.

| Result | Count |
|--------|-------|
| Org-scoped routes with `permpkg.*` or `licensing.*` | All sensitive CRM routes |
| JWT-only org-scoped gaps (registered) | **0** |
| SSE routes with inline `CheckAccess` | chat/events, chat/calls/events, notifications/events |

### Gap report (fixed this pass)

| Route / area | Before | After | Permission key |
|--------------|--------|-------|----------------|
| `GET /api/email-settings/status` | JWT only | `ProtectAnyInUserOrgs` | `settings.view` or `settings.manage` |
| `GET /api/sms-settings/status` | JWT only | `ProtectAnyInUserOrgs` | `settings.view` or `settings.manage` |
| `internal/leads/routes.go` (unregistered) | JWT only | `permpkg.Protect` | `enquiries.*` (defensive if re-wired) |
| Legacy sidebar **Audit Logs** module | No `permissionKey` | `permissionAny` | `settings.view` or `auditlogs.view` |
| SAP toolbar `internalNote` | Unmapped | `toolbarPermissions` | `operations.view` |
| Command palette `permissionAny` | Not supported | `filterByPermission` | any-of keys |

### Gap report (no backend change required)

| Route / area | Current auth | Notes |
|--------------|--------------|-------|
| `GET .../deadlines` | `RequireOrgMember` + service filter | Acceptable; rows filtered per source module |
| `GET .../chat/events`, `.../notifications/events` | JWT + inline `CheckAccess` | SSE cannot use standard middleware; auth in handler |
| `GET .../permissions/me` | JWT | Self permission lookup for UI |
| `GET/PUT .../shortcut-bindings` | JWT | User-scoped preferences |
| `GET/POST .../hrms/me`, `/me/ensure` | JWT | HRMS employee bootstrap |

### Intentionally JWT-only / special

| Route | Reason |
|-------|--------|
| `GET /health` | Public |
| `POST /api/auth/*` | Pre-auth |
| `GET /api/auth/me` | Staff profile |
| `/api/cockpit/*`, `/api/system/*` | Localhost bootstrap |
| `/api/portal/*` | Portal JWT |
| `POST /api/organisations` | Bootstrap create (empty-orgId owner bypass) |

---

## Module permission keys (recent)

| Module | View | Manage / write | Migration |
|--------|------|----------------|-----------|
| Audit logs | `auditlogs.view` (alias) | — | `171` |
| Support desk | `support.view` | `support.reply`, `support.manage` | `113` |
| Retention | `retention.view` | `retention.manage` | `114` |
| Automation | `automation.view` | `automation.manage` | `106` |
| Import/export | `importexport.view` | `importexport.import`, `importexport.export` | `108` |
| Security center | `security.view` | `security.manage` | `109` |
| SLA | `sla.view` | `sla.manage` | `110` |
| AI | `ai.view`, `ai.use` | `ai.manage` | `111` |
| Chat | `communication.chat.view` | `.send`, `.manage`, `.delete`, `.call` | `086`, `169` |
| Mail | `communication.mail.view` | `.send`, `.manage` | `072`–`073` |

Audit log APIs accept `settings.view` **or** `auditlogs.view` (`ProtectAny`).

---

## Remaining risks

| Area | Risk | Mitigation |
|------|------|------------|
| `internal/leads/routes.go` | Dead code (not registered) | Now uses `enquiries.*` if ever wired |
| Cockpit / system routes | Localhost + JWT only | Restrict to deployment network |
| Frontend deep links | User can open URL without nav item | Backend `Protect` is source of truth; 403 toast on API |
| License module gates | Only HRMS, billing, AI use `licensing.Protect` | Extend to other paid modules as needed |
| Legacy sidebar child links | Some children lack `permissionKey` | Parent module gate + backend enforcement |
| Retention archive restore | JSON snapshot restore may skip conflicts | Documented in retention module |

---

## Middleware reference

```go
// Single permission (org from path orgId or id)
permpkg.Protect(permpkg.PermClientsView, handler)

// Any of listed permissions in the request org
permpkg.ProtectAny([]string{permpkg.PermClientsUpdate, permpkg.PermSettingsManage}, handler)

// Any permission in any org the user belongs to (no orgId in path)
permpkg.ProtectAnyInUserOrgs([]string{permpkg.PermMasterDataView, permpkg.PermSettingsView}, handler)

// Active org membership only
permpkg.RequireOrgMember(handler)
```

---

## Frontend RBAC

| Surface | Implementation |
|---------|----------------|
| SAP GUI tree | `DEPARTMENT_PERMISSION_KEYS` + inherited `permissionKey` in `NavigationPane` |
| Legacy sidebar nav | `navigation.ts` `permissionKey` / `permissionAny` + `usePermissions` |
| Quick create | `quickCreateActions.ts` + `QuickCreateMenu` filter |
| Command palette | `commandItems.ts` `filterByPermission` (+ `permissionAny`) |
| Ribbon toolbar | `toolbarPermissions.ts` + `Ribbon.tsx` |
| License lock | `useLicenseFeatures`, `LicenseModuleGate`, nav tree lock icons |
| Page buttons | `useCRMPermissions` / `usePermissions` per page |
| 403 API errors | `setForbiddenHandler` → Ant Design warning toast (`AuthContext`) |

**Owner UI:** `useCRMPermissions` / `usePermissions` treat `role === 'owner'` as full access.  
**Admin:** Uses permission matrix from API (not a UI bypass).

---

## Verification commands

```bash
cd backend && go build ./... && go test ./internal/permissions/...
cd frontend && pnpm exec tsc -b --noEmit && pnpm vitest run src/components/command/commandItems.permission.test.ts
```

Apply migrations through **`171_auditlogs_view_permission.sql`** on existing databases before deploying backend changes.
