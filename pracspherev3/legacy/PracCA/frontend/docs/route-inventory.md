# Frontend Route Inventory

> **Generated:** 2 Aug 2026 · Regenerate: `cd frontend && node scripts/generate-route-inventory.mjs --write`  
> **Machine-readable:** [`scripts/route-inventory.json`](../scripts/route-inventory.json)  
> **Route wiring:** [`src/config/routes.tsx`](../src/config/routes.tsx) · **Shell registry:** [`src/config/sap-gui/implementedRoutes.ts`](../src/config/sap-gui/implementedRoutes.ts) · **Roadmap:** [`src/config/sap-gui/roadmapRoutes.ts`](../src/config/sap-gui/roadmapRoutes.ts)

## Summary (auto-generated)

| Surface | Total | Implemented | Roadmap | Unresolved placeholder |
|---------|------:|------------:|--------:|-----------------------:|
| SAP GUI departments | 269 | 269 | 0 | 0 |
| Legacy sidebar nav | 66 | 66 | 0 | 0 |
| Settings nav | 78 | 78 | 0 | 0 |

---

## Status legend

| Status | Component | Meaning |
|--------|-----------|---------|
| **Implemented** | Real page in `pages/` | Route in `routes.tsx` with UI (API depth varies) |
| **Roadmap** | `PlaceholderPage` + badge | Intentional future work (`roadmapRoutes.ts`); navigable |
| **Redirect** | `<Navigate />` | Legacy alias or canonical route |
| **License gated** | `LicenseModuleGate` | Requires plan module + RBAC (e.g. `/hrms/*`, `/billing/*`) |

---

## SAP GUI roadmap (0)

`roadmapRoutes.ts` is empty. Former roadmap paths are implemented or redirected:

| Path | Behavior |
|------|----------|
| `/dashboard/launchpad` | `LaunchpadPage` |
| `/meetings/agenda-templates` | Redirect → `/calendar/meetings?tab=templates` |
| `/meetings/action-items` | Redirect → `/calendar/follow-ups` |
| `/notifications/scheduled-alerts` | Redirect → `/notifications/rules` |
| `/audit-logs/portal` | `PortalAuditLogsPage` |
| `/audits/calendar` | `AuditCalendarPage` |
| `/audits/analytics` | `AuditAnalyticsPage` |
| `/audits/settings` | `AuditsSettingsPage` |

`/meetings/minutes` is a **redirect** → `/calendar/meetings?tab=mom`.  
`/services/sop` is a **redirect** → `/services/catalog`.

---

## Settings nav

All **78** settings navigation paths resolve to implemented pages or redirects. Notable non-`/settings/*` links:

| Path | Page |
|------|------|
| `/security/dashboard` | `SecurityDashboardPage` |
| `/sla/dashboard` | `SlaDashboardPage` |
| `/admin/dashboard` | `AdminDashboardPage` |
| `/settings/whatsapp-templates` | Redirect → `/settings/templates?tab=whatsapp` |

---

## Explicit legacy stubs (`routes.tsx`)

| Path | Behavior |
|------|----------|
| `/employees/work-allocation` | Redirect → `/hrms/timesheets` |
| `/employees/performance` | Redirect → `/hrms/reports` |
| `/client-portal` | Parent redirect hub → `/client-portal/dashboard` |

---

## Permission vs license (frontend)

| Check | Hook / component | Purpose |
|-------|------------------|---------|
| RBAC | `useCRMPermissions`, `PermissionGate` | Org-scoped permission keys |
| License | `LicenseModuleGate`, `useLicenseFeatures` | Plan module entitlements |
| Nav filter | `navigation.ts` + sidebar | Hides items user cannot access |
| Command palette | `commandItems.ts` + `useCommandPalette` | Disables unresolvable routes; roadmap routes stay enabled with `(roadmap)` hint |

---

## Audit commands

```bash
cd frontend && node scripts/generate-route-inventory.mjs --write
cd frontend && node scripts/audit-placeholder-routes.mjs
```
