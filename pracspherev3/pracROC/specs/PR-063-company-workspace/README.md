# PR-063-company-workspace — README.md

## Overview

**PR-063 — Company Workspace (Phase 1: shell)** lets a compliance professional open one company and work on it with the firm-level menus out of the way. Opening a company from the company list replaces the firm sidebar with the company's own sections (Overview, Masters, Meetings, Corporate Actions, Annual Filing, Compliance Tracker, Associated Companies, Documents, Reports). The header shows the company, a **Switch company** picker and **Exit company**.

Phase 1 is the shell only: addresses, layout, resume, open tabs, focus mode, the Ctrl+K / Ctrl+S / Esc shortcuts, the unsaved-changes guard, quiet autosave building blocks and a notification bell that waits while a form is in progress. Sections that already have company-filtered screens show them (Overview, Company Master, Financial Years, MCA Comparison, Meetings, Annual Filing, Compliance, Documents). The rest show a calm "not available yet" page that points to the firm-wide screen. Later phases (Masters, Meetings and corporate actions, Annual filing, Compliance tracker, Client data link, DSC and MCA records) fill them in. They are described in the master build brief and are not specified here.

> This batch holds no statutory rules, due dates or form logic. It changes navigation and stores per-user screen preferences only.

---

## Specification ID

```text
PR-063
```

Requirement code used in this folder: `CWS` (for example `REQ-CWS-FE-001`).

---

## Status

| Area | Status | Evidence path |
| --- | --- | --- |
| Workspace addresses, parsing and link scoping | Built | `frontend/src/features/company-workspace/workspaceRoutes.ts` |
| Company layout, sidebar, header, open tabs | Built | `frontend/src/layouts/CompanyWorkspaceLayout.tsx`, `features/company-workspace/components/` |
| Workspace context (resume, focus mode, guard, shortcuts) | Built | `features/company-workspace/CompanyWorkspaceContext.tsx` |
| Per-user preferences table, API, migration `0063_user_preferences` | Built | `backend/app/api/v1/preferences.py`, `backend/app/models/user_preference.py` |
| Old `#entities/<id>` pages redirect into the workspace | Built | `legacyEntityRedirect()`, `resolvePage()` in `frontend/src/App.tsx` |
| Company-filtered Meetings, Annual Filing, Compliance, Documents | Built | `entityId` prop on each dashboard page |
| Autosave hook and "Saved 2 min ago" indicator | Partial | Built and unit-tested; no form uses autosave yet (Phase 2 forms will) |
| Ctrl+S and unsaved-changes guard on a real form | Partial | Wired into Edit Company Master only |
| Per-company assignment (who may see which company) | Planned | Separate phase straight after Phase 1 |
| Masters, Corporate Actions, Associated Companies, Reports content | Interim | Firm pages locked to the company (Directors, Shareholders, Capital, Certificates, Corporate Actions); 9 registry Masters tabs incl. Auditors and Index of Charges built in PR-064 (`specs/PR-064-company-masters/`); placeholders for Associated Companies, Reports in `WorkspaceSectionPage.tsx` |

[SPEC.md](SPEC.md) · [REQUIREMENTS.md](REQUIREMENTS.md) · [ACCEPTANCE.md](ACCEPTANCE.md) · [API.md](API.md) · [DATABASE.md](DATABASE.md) · [FRONTEND.md](FRONTEND.md) · [BACKEND.md](BACKEND.md) · [SECURITY.md](SECURITY.md) · [TESTING.md](TESTING.md) · [MIGRATION.md](MIGRATION.md) · [CHECKLIST.md](CHECKLIST.md)

## Related

- [PR-006-entity-master](../PR-006-entity-master/README.md), [PR-007-company-master](../PR-007-company-master/README.md), [PR-024-meetings](../PR-024-meetings/README.md), [PR-019-annual-filing](../PR-019-annual-filing/README.md), [PR-014-compliance-engine](../PR-014-compliance-engine/README.md), [PR-013-documents](../PR-013-documents/README.md)
- [docs/architecture/frontend-architecture.md](../../docs/architecture/frontend-architecture.md)

_Last reviewed: 2026-10-09 (static review of the working tree, plus the test runs recorded in TESTING.md)._
