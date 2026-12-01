# PR-014-compliance-engine — FRONTEND.md

## 1. Purpose

Screens, routes, client functions and shared helpers of the compliance engine as they exist in `frontend/src` on 2026-10-03, mapped against mocks `13.4 compliance-dashboard.png` and `13.3 compliance-checklist.png`. The calendar is in [PR-015](../PR-015-compliance-calendar-reminders/FRONTEND.md); tasks and approvals in [PR-016](../PR-016-workflow-tasks/FRONTEND.md). Visual rules are in root `DESIGN.md`. The screens were checked with a mocked API (screenshots), not against a live backend.

---

## 2. Routes and navigation

| Hash | Component | State |
|---|---|---|
| `#compliance` | `ComplianceDashboardPage` | Built |
| `#compliance/checklist` | `ComplianceChecklistPage` | Built; `?item=<id>` selects an item |
| `#compliance/rules` | `ComplianceRulesPage` | Partial (read-only list on the `Page` frame) |

Sidebar group `compliance`: Compliance Dashboard, Compliance Calendar, Compliance Checklist, Compliance Rules, Reminder Rules. Other screens link to items with `#compliance/checklist?item=<id>` (dashboard tables, calendar, My Work, Approvals).

---

## 3. API client — `frontend/src/api/compliance.ts`

`listComplianceRules`, `listComplianceItems`, `createComplianceItem` (`POST /compliance/items`), `updateComplianceItem` (`PATCH /compliance/items/{id}`: owner, due date, status, priority, notes), `listComplianceItemHistory` (`GET /compliance/items/{id}/history`). Rule create / update have no client function.

---

## 4. Shared helpers

- `frontend/src/utils/compliance.ts`: `isComplianceDone`, `complianceBucket`, `complianceHealth` (unchanged).
- `frontend/src/utils/complianceLifecycle.ts` (tested in `complianceLifecycle.test.ts`): the generic working stages Documents → Preparation → Review → Filing → Evidence. Each stage lists the free-form status codes that place an item there (for example `UNDER_REVIEW`, `IN_REVIEW`, `PENDING_REVIEW` → Review); an unknown status counts as the first stage and a done item as past all stages. `nextStageStatus` returns the first code of the next stage, or `COMPLETED` after Evidence. `complianceState` gives one dashboard state per item: Completed, Overdue, Due Soon (within `DUE_SOON_DAYS` = 15), Under Review, In Preparation, Upcoming. The stages are not tied to any form; no MCA form logic is involved.
- `pages/compliance/components/complianceShared.tsx`: `useComplianceTypes` (types in use plus those of configured rules) and `CreateComplianceModal` (company, optional rule — choosing one fills title, type, form and priority from the rule — title, type, form / regulation, due date, owner, priority, notes; created with status `UPCOMING`).
- `pages/work/components/taskShared.tsx`: `useMemberNames` (owner names from `GET /access/members`) and `CreateTaskModal`.

---

## 5. Screens

### 5.1 Compliance Dashboard — `ComplianceDashboardPage.tsx` (mock 13.4)

- Filters: entity, compliance type, owner (including Unassigned), status (dashboard state), Reset.
- Cards: Total Applicable, Upcoming, Due Soon, Overdue, Completed, Under Review; each filters the page.
- Charts: status donut; open items by due month for the next six months, stacked upcoming / due soon / overdue; entity compliance health donut (`complianceHealth` per entity).
- Panels: compliance by type, top entities by pending items (overdue, due soon, total), pending by owner, upcoming, overdue and recently completed items.
- Actions: Add Compliance, Open Calendar, Checklist, Export Report (CSV).
- Not built: financial-year and client filters, trend deltas, "Generate Checklist" and "Send Reminder" (no generation engine, no reminder delivery).

### 5.2 Compliance Checklist — `ComplianceChecklistPage.tsx` (mock 13.3)

- Cards: average checklist progress (ring, completed of total), Documents Pending (open items at the first stage), Review Pending, Overdue Items.
- Filters: entity, type, current step, owner, search.
- Table: compliance, form / regulation, entity, due date (red when overdue), owner, step dots, progress bar, stored status.
- Detail panel for the selected item: stage stepper and progress ring; "Move to <next stage>" (writes the next stage's status; the server records `STATUS_CHANGED` with the actor and stamps `completed_date` on completion), Create Task (pre-linked to the item), Assign Owner; key dates, assignment, latest activity from the item history.
- Header actions: Add Compliance, Assign Owner, Mark Complete.
- Not built: required-documents list and "Request Document", "Open Filing" (no item-to-document or item-to-filing relation), reviewer column (no reviewer field).

### 5.3 Compliance Rules — `ComplianceRulesPage.tsx`

Read-only rule list, moved onto the `Page` frame; data fetching unchanged.

---

## 6. State and caching

`useTenantQuery` keys `['compliance', 'items']`, `['compliance', 'rules']`, `['compliance', 'rules', 'active']`, `['compliance', 'items', id, 'history']`, `['access', 'members']`, `['entities']`. Writes invalidate `['tenant']`. The checklist selection lives in the URL, so it survives reload and can be linked.

---

## 7. Loading, empty and error states

Dashboard and checklist use `QueryState` and explicit empty text ("Nothing upcoming", "No compliance items yet"). Write failures show the API detail. The rules page still has no error state (PR-058 low finding).

---

## 8. Permission-aware UI

Not role-gated. Item create and update require owner / admin on the server; the owner must be a member of the tenant.

---

## 9. Mapping to mock screens

| Mock | Route | Coverage |
|---|---|---|
| `13.4 compliance-dashboard.png` | `#compliance` | Built; FY / client filters, trend deltas, Generate Checklist and Send Reminder omitted |
| `13.3 compliance-checklist.png` | `#compliance/checklist` | Built; required documents, Request Document, Open Filing and reviewer omitted (no backend relation) |

---

## 10. Design-system usage and accessibility

`Page`, `StatCard` / `StatGrid`, `SectionCard` / `CardLink`, `FilterBar`, `DonutChart`, `StatusTag` (stage-state tones from `COMPLIANCE_STATE_META`), `ActivityList`, `KeyValueGrid`, `QueryState`; antd `Progress`, `Steps`. Step dots carry an `aria-label` ("2 of 5 steps complete") and a title per stage; tables sit in `.pr-table-wrap`. No high or medium PR-058 finding.

---

## 11. Gaps against target

1. Items are created by hand; nothing generates them from rules (no engine).
2. Stages are derived from the status text; there is no stored per-item checklist with documents and evidence.
3. No rule create / edit screen.
4. No component or browser tests beyond `complianceLifecycle.test.ts` and route resolution.
