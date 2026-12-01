# Staff CRM — Placeholder Route Implementation Plan

> **Updated:** 30 June 2026  
> **Sources:** `routes.tsx`, `implementedRoutes.ts`, `departments.ts`, `placeholderRoutes.ts`, `roadmapRoutes.ts`, `settingsNavigation.ts`, `generate-route-inventory.mjs`  
> **Inventory run:** `node frontend/scripts/generate-route-inventory.mjs` — SAP **235** implemented / **5** roadmap / **0** unresolved; sidebar **66/66**; settings **77/77**.

## Current status (30 Jun 2026)

| Surface | Placeholders | Notes |
|---------|-------------|-------|
| Legacy sidebar (`navigation.ts`) | **0** | Workflows, checklists, documents, compliance, calendar, communication, approvals, master data, audit logs — all implemented |
| Settings nav | **0** | `/settings/whatsapp-templates` redirects; security/SLA/admin dashboards are real pages |
| SAP GUI | **5 roadmap** | See `roadmapRoutes.ts` — show Roadmap badge in SAP nav + command palette hint |

Unresolved `PlaceholderPage` stubs (no roadmap badge) should be **0** for any path reachable from primary navigation.

---

## How placeholders are wired

| Mechanism | Component | Config source |
|-----------|-----------|---------------|
| Sidebar nav gaps | `PlaceholderPage` | `collectPlaceholderRoutes()` — paths in `navigation.ts` not in `implementedPaths` |
| SAP GUI nav gaps | `PlaceholderPage` | `toSapGuiPlaceholderRouteObjects()` — paths in `departments.ts` where `!isShellRouteImplemented()` |
| Client portal children | `PlaceholderPage` | `collectClientPortalPlaceholderRoutes()` |
| Settings children | `SettingsPlaceholderPage` | `collectSettingsPlaceholderRoutes()` — paths in `settingsNavigation.ts` not in `settingsImplementedPaths` |
| Explicit stubs | `PlaceholderPage` | Hard-coded in `routes.tsx` (`/reg-mate`, `/visitors`, `/client-portal`, employee stubs) |
| Redirects | `Navigate` / `RedirectPreserveSearch` | Not placeholders — listed only when nav should be updated |

**Legend — Backend API:** `Yes` = routes registered in Go API; `Partial` = related API exists but not dedicated; `Yes*` = handler exists but DB migration missing (will fail on fresh DB); `No` = no backend module.

**Legend — Action:** `Implement` = build real page; `Redirect` = point nav to existing route; `Remove` = drop from nav until built; `Keep` = leave stub intentionally.

**Legend — Priority:** `High` | `Medium` | `Low`

---

## Dashboard

| Route path | Currently rendered component | Backend API | Suggested page component | Suggested API client | Action | Priority |
|------------|------------------------------|-------------|--------------------------|----------------------|--------|----------|
| `/dashboard/launchpad` | `PlaceholderPage` (SAP auto-placeholder) | Partial — `GET /api/organisations/{orgId}/dashboard` summary only | `LaunchpadPage` | `api/dashboard.ts` (extend with widgets/modules) | Implement | Low |

**Notes:** `/dashboard/overview`, `/attendance`, `/task`, `/timesheet`, `/sales` are **implemented** (`DashboardPage`, `EmployeeDashboardLayout` tabs). Only SAP “Launchpad” is a placeholder.

---

## Documents

| Route path | Currently rendered component | Backend API | Suggested page component | Suggested API client | Action | Priority |
|------------|------------------------------|-------------|--------------------------|----------------------|--------|----------|
| `/documents/repository` | `PlaceholderPage` | Yes — `internal/documents` vault list/upload | `DocumentsVaultPage` (view=`repository`) or alias | `api/documentsVault.ts` | Redirect → `/documents/vault` | Low |
| `/documents/client` | `PlaceholderPage` | Yes — client-scoped docs on same vault API | `DocumentsVaultPage` (filter `client`) | `api/documentsVault.ts` | Implement (vault filter tab) | Medium |
| `/documents/organisation` | `PlaceholderPage` | Yes — org-level folders/docs | `DocumentsVaultPage` (filter `organisation`) | `api/documentsVault.ts` | Implement (vault filter tab) | Medium |
| `/documents/employee` | `PlaceholderPage` | Partial — HRMS doc types in `068`; no staff employee-doc API | `EmployeeDocumentsPage` | `api/hrms.ts` (new resource) | Implement | Medium |
| `/documents/types` | `PlaceholderPage` | Partial — `master_lookup_items` + `hrms_document_types` | `DocumentTypesPage` | `api/masterData.ts` or `api/hrms.ts` | Redirect → `/master-data/document-types` or implement | Low |
| `/documents/expiring` | `PlaceholderPage` | No — expiry not tracked in vault schema | `ExpiringDocumentsPage` | `api/documentsVault.ts` (extend) | Implement (needs migration for expiry dates) | Medium |

**Notes:** `/documents/vault`, `/upload`, `/folders`, `/templates`, `/generated` render **`DocumentsVaultPage`** (implemented). `/documents` redirects to vault.

---

## Compliance

| Route path | Currently rendered component | Backend API | Suggested page component | Suggested API client | Action | Priority |
|------------|------------------------------|-------------|--------------------------|----------------------|--------|----------|
| `/compliance/mca` | `PlaceholderPage` | Yes* — `GET/POST .../compliance-filings` (`compliance_filings` table **missing migration**) | `ComplianceFilingsPage` (type=MCA) | `api/compliance.ts` (new) | Implement | High |
| `/compliance/gst` | `PlaceholderPage` | Yes* | `ComplianceFilingsPage` (type=GST) | `api/compliance.ts` | Implement | High |
| `/compliance/income-tax` | `PlaceholderPage` | Yes* | `ComplianceFilingsPage` (type=IT) | `api/compliance.ts` | Implement | High |
| `/compliance/roc` | `PlaceholderPage` | Yes* | `ComplianceFilingsPage` (type=ROC) | `api/compliance.ts` | Implement | High |
| `/compliance/annual` | `PlaceholderPage` | Yes* | `ComplianceFilingsPage` (type=Annual) | `api/compliance.ts` | Implement | Medium |
| `/compliance/due-dates` | `PlaceholderPage` | Partial — calendar events + filings due dates | `ComplianceDueDatesPage` | `api/compliance.ts`, `api/calendar.ts` | Implement | Medium |
| `/compliance/status` | `PlaceholderPage` | Yes* | `ComplianceStatusPage` | `api/compliance.ts` | Implement | Medium |
| `/compliance/client-history` | `PlaceholderPage` | Yes* | `ClientComplianceHistoryPage` | `api/compliance.ts` | Implement | Medium |
| `/compliance` (SAP dept root) | Redirect → `/compliance/calender` | Yes* | — | — | Redirect (keep) | — |
| `/compliance/calender` | `LazyCalendarPage` | Yes — `calendar-events` | — (implemented) | `api/calendar.ts` | — | — |
| `/compliance/tds` (SAP) | `PlaceholderPage` | Yes* | `ComplianceFilingsPage` (type=TDS) | `api/compliance.ts` | Implement | High |
| `/compliance/mca-roc` (SAP) | `PlaceholderPage` | Yes* | Redirect → `/compliance/mca` or `/compliance/roc` | `api/compliance.ts` | Redirect or merge nav labels | Medium |
| `/compliance/epfo-esic` (SAP) | `PlaceholderPage` | Yes* | `ComplianceFilingsPage` (type=EPFO/ESIC) | `api/compliance.ts` | Implement | Medium |
| `/compliance/professional-tax` (SAP) | `PlaceholderPage` | Yes* | `ComplianceFilingsPage` (type=PT) | `api/compliance.ts` | Implement | Low |
| `/compliance/due-date-calendar` (SAP) | `PlaceholderPage` | Partial | Redirect → `/compliance/due-dates` | `api/compliance.ts` | Redirect | Low |

**Notes:** Requires migration `074_compliance_filings.sql` before API works on fresh DB.

---

## Calendar

| Route path | Currently rendered component | Backend API | Suggested page component | Suggested API client | Action | Priority |
|------------|------------------------------|-------------|--------------------------|----------------------|--------|----------|
| `/calendar/due-dates` | `PlaceholderPage` | Partial — calendar events + compliance filings | `CalendarDueDatesPage` | `api/calendar.ts`, `api/compliance.ts` | Implement | Medium |
| `/calendar/reminders` | `PlaceholderPage` | Partial — notifications scheduler | `CalendarRemindersPage` | `api/notifications.ts`, `api/calendar.ts` | Implement | Medium |
| `/calendar/events` (SAP) | `PlaceholderPage` | Yes — `calendar-events` CRUD | `CalendarEventsPage` | `api/calendar.ts` | Implement or redirect → `/calendar/calendar` | Medium |

**Notes:** `/calendar`, `/calendar/calendar`, `/calendar/meetings`, `/calendar/follow-ups` are **implemented** (`MoMDashboardPage`, `LazyCalendarPage`, `MeetingsPage`, `FollowUpsPage`).

---

## Communication

| Route path | Currently rendered component | Backend API | Suggested page component | Suggested API client | Action | Priority |
|------------|------------------------------|-------------|--------------------------|----------------------|--------|----------|
| `/communication` | `PlaceholderPage` | Partial — module root unused | Redirect target | — | Redirect → `/communication/mail/inbox` | Low |
| `/communication/client-messages` | `PlaceholderPage` | Partial — `messages` API (email/SMS) | `ClientMessagesPage` | `api/communication.ts` | Implement | Medium |
| `/communication/shared-inbox` | `PlaceholderPage` | Yes — shared mailbox in `mailclient` (`073`) | `SharedInboxPage` | `api/mailClient.ts` | Implement | Medium |
| `/communication/messages` (SAP) | `PlaceholderPage` | Yes — `messages` CRUD | `MessagesListPage` | `api/communication.ts` | Redirect → `/communication/emails` or implement unified inbox | Low |
| `/communication/email-templates` (SAP) | `PlaceholderPage` | Yes — `email-templates` | Redirect → `/settings/templates` | `api/communication.ts` | Redirect | Low |
| `/communication/sms-templates` (SAP) | `PlaceholderPage` | Yes — `sms-templates` | Redirect → `/settings/templates` | `api/communication.ts` | Redirect | Low |
| `/communication/templates` (SAP) | Redirect → `/settings/email-templates` → `/settings/templates` | Yes | — | — | Redirect (keep) | — |
| `/communication/whatsapp-settings` (SAP) | `PlaceholderPage` | Yes — `whatsapp-settings` | Redirect → `/settings/whatsapp-settings` | `api/whatsapp.ts` | Redirect | Low |
| `/communication/whatsapp-campaigns` (SAP) | `PlaceholderPage` | Yes — `whatsapp-campaigns` | `WhatsAppCampaignsPage` | `api/whatsapp.ts` | Implement (or tab on `WhatsAppPage`) | Medium |
| `/communication/logs` (SAP) | `PlaceholderPage` | Partial — mail audit logs only | Redirect → `/communication/mail/logs` | `api/mailClient.ts` | Redirect | Low |

**Notes:** Mail routes (`/communication/mail/*`), `/communication/emails`, `/sms`, `/whatsapp`, `/notifications` are **implemented**. `MailRulesPage` is wired but “Add rule” UI is disabled (partial, not a route placeholder).

---

## Approvals

| Route path | Currently rendered component | Backend API | Suggested page component | Suggested API client | Action | Priority |
|------------|------------------------------|-------------|--------------------------|----------------------|--------|----------|
| `/approvals` | `PlaceholderPage` | Partial — generic `approvals` + HRMS pending | Redirect | — | Redirect → `/hrms/approvals` | Low |
| `/approvals/pending` | `PlaceholderPage` | Yes — `hrms/approvals/pending` | Redirect → `/hrms/approvals` | `api/hrms.ts` | Redirect | Low |
| `/approvals/documents` | `PlaceholderPage` | Partial — `approval_requests` table | `DocumentApprovalsPage` | `api/approvals.ts` (new) | Implement | Medium |
| `/approvals/workflows` | `PlaceholderPage` | Partial — workflows + approvals | `WorkflowApprovalsPage` | `api/approvals.ts`, `api/workflows.ts` (new) | Implement | Medium |
| `/approvals/billing` | `PlaceholderPage` | Partial — billing + approvals | `BillingApprovalsPage` | `api/approvals.ts`, `api/billing.ts` | Implement | Medium |
| `/approvals/manager-review` | `PlaceholderPage` | Partial — HRMS approvals | Redirect → `/hrms/approvals` | `api/hrms.ts` | Redirect | Low |
| `/approvals/approved` (SAP) | `PlaceholderPage` | Yes — `GET .../approvals` filter | `ApprovedApprovalsPage` | `api/approvals.ts` | Implement | Medium |
| `/approvals/rejected` (SAP) | `PlaceholderPage` | Yes | `RejectedApprovalsPage` | `api/approvals.ts` | Implement | Medium |
| `/approvals/history` (SAP) | `PlaceholderPage` | Yes | `ApprovalHistoryPage` | `api/approvals.ts` | Implement | Medium |

**Notes:** `/hrms/approvals` → **`ApprovalsPage`** (implemented).

---

## Client Portal (staff CRM admin)

| Route path | Currently rendered component | Backend API | Suggested page component | Suggested API client | Action | Priority |
|------------|------------------------------|-------------|--------------------------|----------------------|--------|----------|
| `/client-portal` | `PlaceholderPage` ("Portal Dashboard") | Partial — portal-access list | `ClientPortalDashboardPage` | `api/clientPortal.ts` | Implement | High |
| `/client-portal/checklists` | `PlaceholderPage` | Partial — portal checklist APIs | `ClientPortalChecklistsPage` | `api/clientPortal.ts`, `api/portalApi.ts` | Implement | High |
| `/client-portal/documents` | `PlaceholderPage` | Partial — portal document handlers | `ClientPortalDocumentsPage` | `api/clientPortal.ts` | Implement | High |
| `/client-portal/tasks` | `PlaceholderPage` | Partial — portal task handlers | `ClientPortalTasksPage` | `api/clientPortal.ts` | Implement | High |
| `/client-portal/communication` | `PlaceholderPage` | No dedicated staff view | `ClientPortalCommunicationPage` | `api/clientPortal.ts` (new) | Implement | Medium |
| `/client-portal/settings` | `PlaceholderPage` | Partial — overlaps `/settings/client-portal` | Redirect → `/settings/client-portal` | `api/clientPortal.ts` | Redirect | Low |
| `/client-portal/dashboard` (SAP) | `PlaceholderPage` | Partial | Same as `/client-portal` | `api/clientPortal.ts` | Redirect → implement root dashboard | High |
| `/client-portal/payments` (SAP) | `PlaceholderPage` | Partial — portal payments | `ClientPortalPaymentsPage` | `api/clientPortal.ts` | Implement | Medium |
| `/client-portal/notifications` (SAP) | `PlaceholderPage` | Partial — portal notifications | `ClientPortalNotificationsPage` | `api/clientPortal.ts` | Implement | Medium |
| `/client-portal/support-tickets` (SAP) | `PlaceholderPage` | Yes — `support-tickets` | `ClientPortalSupportTicketsPage` | `api/supportTickets.ts` | Implement | Medium |

**Notes:** `/client-portal/login-access` → **`ClientPortalLoginAccessPage`** (implemented).

---

## Master Data

| Route path | Currently rendered component | Backend API | Suggested page component | Suggested API client | Action | Priority |
|------------|------------------------------|-------------|--------------------------|----------------------|--------|----------|
| `/master-data` | `PlaceholderPage` | Partial — `GET /api/master-data` | Redirect → `/master-data/lookups` | `api/masterData.ts` | Redirect | Low |
| `/master-data/services` | `PlaceholderPage` | Yes — services catalog | Redirect → `/settings/service-catalog` | `api/services.ts` | Redirect | Low |
| `/master-data/checklists` | Redirect → `/settings/checklist-master` | Yes | — | `api/checklists.ts` | Redirect (keep) | — |
| `/master-data/document-types` | `PlaceholderPage` | Partial — lookup + HRMS doc types | `MasterDataDocumentTypesPage` | `api/masterData.ts` | Implement | Medium |
| `/master-data/countries` | `PlaceholderPage` | Partial — `master_lookup_items` category | `MasterDataLookupPage` (category=country) | `api/masterData.ts` | Implement | Medium |
| `/master-data/states` | `PlaceholderPage` | Partial — lookup category | `MasterDataLookupPage` (category=state) | `api/masterData.ts` | Implement | Medium |
| `/master-data/organisation-types` | `PlaceholderPage` | Partial — lookup / redirect from settings | `MasterDataLookupPage` | `api/masterData.ts` | Implement | Medium |
| `/master-data/client-types` | `PlaceholderPage` | Partial — lookup | `MasterDataLookupPage` (category=client_type) | `api/masterData.ts` | Implement | Medium |
| `/master-data/task-status` | `PlaceholderPage` | Partial — lookup | `MasterDataLookupPage` (category=task_status) | `api/masterData.ts` | Implement | Low |
| `/master-data/lead-status` | `PlaceholderPage` | Partial — enquiry statuses in code | `MasterDataLookupPage` (category=lead_status) | `api/masterData.ts` | Implement | Low |
| `/master-data/billing-items` | `PlaceholderPage` | Partial — invoice line services | `MasterDataBillingItemsPage` | `api/services.ts`, `api/billing.ts` | Implement | Low |
| `/master-data/lookups` (SAP) | `PlaceholderPage` | Yes — `GET /api/master-data` | `MasterDataLookupPage` | `api/masterData.ts` | Implement | Medium |
| `/master-data/departments` (SAP) | `PlaceholderPage` | Yes — HRMS settings departments | Redirect → `/hrms/settings` | `api/hrms.ts` | Redirect | Low |
| `/master-data/designations` (SAP) | `PlaceholderPage` | Yes — HRMS | Redirect → `/hrms/settings` | `api/hrms.ts` | Redirect | Low |
| `/master-data/leave-types` (SAP) | `PlaceholderPage` | Yes — HRMS | Redirect → `/hrms/settings` | `api/hrms.ts` | Redirect | Low |
| `/master-data/expense-categories` (SAP) | `PlaceholderPage` | Partial — expense book | Redirect → `/expenses` or HRMS | `api/hrms.ts` | Redirect | Low |
| `/master-data/payroll-components` (SAP) | `PlaceholderPage` | Yes — HRMS payroll components | Redirect → `/hrms/settings` | `api/hrms.ts` | Redirect | Low |
| `/master-data/work-locations` (SAP) | `PlaceholderPage` | Yes — HRMS | Redirect → `/hrms/settings` | `api/hrms.ts` | Redirect | Low |

---

## Settings

All routes below use **`SettingsPlaceholderPage`** unless noted. Implemented settings pages use real components (see bottom).

| Route path | Currently rendered component | Backend API | Suggested page component | Suggested API client | Action | Priority |
|------------|------------------------------|-------------|--------------------------|----------------------|--------|----------|
| `/settings/branches` | `SettingsPlaceholderPage` | No — org branches not modeled | `OrganisationBranchesPage` | `api/organisations.ts` (extend) | Implement | Medium |
| `/settings/directors-partners` | `SettingsPlaceholderPage` | Partial — client related persons pattern | `DirectorsPartnersPage` | `api/organisations.ts` (new) | Implement | Medium |
| `/settings/branding` | `SettingsPlaceholderPage` | No | `OrganisationBrandingPage` | `api/organisations.ts` (extend) | Implement | Low |
| `/settings/teams` | `SettingsPlaceholderPage` | Partial — `teams` API | `TeamsSettingsPage` | `api/teams.ts` | Implement | Medium |
| `/settings/departments` | `SettingsPlaceholderPage` | Partial — HRMS departments | Redirect → `/hrms/settings` | `api/hrms.ts` | Redirect | Low |
| `/settings/designations` | `SettingsPlaceholderPage` | Partial — HRMS | Redirect → `/hrms/settings` | `api/hrms.ts` | Redirect | Low |
| `/settings/country-wise-checklists` | `SettingsPlaceholderPage` | No | `CountryWiseChecklistsPage` | `api/checklists.ts` (extend) | Implement | Low |
| `/settings/service-wise-checklists` | `SettingsPlaceholderPage` | No | `ServiceWiseChecklistsPage` | `api/checklists.ts` (extend) | Implement | Low |
| `/settings/document-master` | `SettingsPlaceholderPage` | Partial — documents + lookups | `DocumentMasterSettingsPage` | `api/documentsVault.ts`, `api/masterData.ts` | Implement | Medium |
| `/settings/status-master` | `SettingsPlaceholderPage` | Partial — lookups | `StatusMasterPage` | `api/masterData.ts` | Implement | Low |
| `/settings/workflow-templates` | `SettingsPlaceholderPage` | Yes* — `workflow-templates` (**missing migration**) | `WorkflowTemplatesPage` | `api/workflows.ts` (new) | Implement | High |
| `/settings/task-templates` | `SettingsPlaceholderPage` | No | `TaskTemplatesSettingsPage` | `api/tasks.ts` (extend) | Implement | Medium |
| `/settings/approval-flows` | `SettingsPlaceholderPage` | Partial — approvals module | `ApprovalFlowsSettingsPage` | `api/approvals.ts` | Implement | Medium |
| `/settings/sla-settings` | `SettingsPlaceholderPage` | No | `SlaSettingsPage` | New settings API | Implement | Low |
| `/settings/deadline-rules` | `SettingsPlaceholderPage` | No | `DeadlineRulesPage` | New settings API | Implement | Low |
| `/settings/whatsapp-templates` | `SettingsPlaceholderPage` | Partial — WhatsApp/SMS templates | Redirect → `/settings/templates?tab=whatsapp` | `api/whatsapp.ts` | Redirect | Low |
| `/settings/client-login` | `SettingsPlaceholderPage` | Partial — portal access | Redirect → `/client-portal/login-access` | `api/clientPortal.ts` | Redirect | Low |
| `/settings/client-permissions` | `SettingsPlaceholderPage` | No | `ClientPortalPermissionsPage` | `api/clientPortal.ts` (extend) | Implement | Medium |
| `/settings/client-document-upload` | `SettingsPlaceholderPage` | Partial — portal upload settings | `ClientPortalUploadSettingsPage` | `api/clientPortal.ts` | Implement | Medium |
| `/settings/client-checklist-view` | `SettingsPlaceholderPage` | No | `ClientPortalChecklistViewSettingsPage` | `api/clientPortal.ts` | Implement | Low |
| `/settings/invoice-settings` | `SettingsPlaceholderPage` | No | Part of billing settings | `api/billingSettings.ts` (new) | Implement | High |
| `/settings/payment-settings` | `SettingsPlaceholderPage` | No | Part of billing settings | `api/billingSettings.ts` | Implement | High |
| `/settings/tax-settings` | `SettingsPlaceholderPage` | No | Part of billing settings | `api/billingSettings.ts` | Implement | High |
| `/settings/receipt-settings` | `SettingsPlaceholderPage` | No | Part of billing settings | `api/billingSettings.ts` | Implement | Medium |
| `/settings/payment-gateways` | `SettingsPlaceholderPage` | No | `PaymentGatewaysPage` | `api/billingSettings.ts` | Implement | Medium |
| `/settings/security` | `SettingsPlaceholderPage` | No | `SecuritySettingsPage` | New settings API | Implement | Medium |
| `/settings/two-factor-auth` | `SettingsPlaceholderPage` | No | `TwoFactorAuthPage` | `api/auth.ts` (extend) | Implement | Low |
| `/settings/password-policy` | `SettingsPlaceholderPage` | No | `PasswordPolicyPage` | New settings API | Implement | Low |
| `/settings/session-management` | `SettingsPlaceholderPage` | No | `SessionManagementPage` | New settings API | Implement | Low |
| `/settings/audit-log-settings` | `SettingsPlaceholderPage` | No | `AuditLogSettingsPage` | `api/auditLogs.ts` (extend) | Implement | Low |
| `/settings/data-retention` | `SettingsPlaceholderPage` | No | `DataRetentionPage` | New settings API | Implement | Low |
| `/settings/sendgrid` | `SettingsPlaceholderPage` | No | `SendGridIntegrationPage` | `api/integrations.ts` (new) | Implement | Low |
| `/settings/google-drive` | `SettingsPlaceholderPage` | No | `GoogleDriveIntegrationPage` | `api/integrations.ts` | Implement | Low |
| `/settings/google-calendar` | `SettingsPlaceholderPage` | No | `GoogleCalendarIntegrationPage` | `api/integrations.ts` | Implement | Low |
| `/settings/razorpay` | `SettingsPlaceholderPage` | No | `RazorpayIntegrationPage` | `api/integrations.ts` | Implement | Medium |
| `/settings/tally` | `SettingsPlaceholderPage` | No | `TallyIntegrationPage` | `api/integrations.ts` | Implement | Low |
| `/settings/mca-api` | `SettingsPlaceholderPage` | No | `McaApiIntegrationPage` | `api/integrations.ts` | Implement | Low |
| `/settings/backup` | `SettingsPlaceholderPage` | Partial — system backups API (localhost) | Redirect → `/system/backups` | `api/system.ts` | Redirect | Low |
| `/settings/restore` | `SettingsPlaceholderPage` | Partial — system API | `SettingsRestorePage` or redirect | `api/system.ts` | Redirect | Low |
| `/settings/import-data` | `SettingsPlaceholderPage` | No | `ImportDataPage` | New import API | Implement | Low |
| `/settings/export-data` | `SettingsPlaceholderPage` | Partial — report export | `ExportDataPage` | `api/reports.ts` | Implement | Low |
| `/settings/data-migration` | `SettingsPlaceholderPage` | No | `DataMigrationPage` | New migration API | Implement | Low |
| `/settings/users-roles/permissions` (SAP) | `SettingsPlaceholderPage` | Yes — permissions matrix | Redirect → `/settings/permissions` | `api/permissions.ts` | Redirect | Low |

### Settings routes marked implemented but still stubbed

| Route path | Currently rendered component | Backend API | Suggested page component | Suggested API client | Action | Priority |
|------------|------------------------------|-------------|--------------------------|----------------------|--------|----------|
| `/settings/billing` | **`SettingsPlaceholderPage`** via `BillingInvoiceSettingsPage` | No dedicated billing-settings API | `BillingInvoiceSettingsPage` (real) | `api/billingSettings.ts` (new) | Implement | **High** |

### Settings routes implemented (not placeholders)

`/settings`, `/settings/company-profile`, `/settings/users-roles`, `/settings/email-sms`, `/settings/organisation`, `/settings/users`, `/settings/checklist-master`, `/settings/email-settings`, `/settings/sms-settings`, `/settings/whatsapp-settings`, `/settings/templates`, `/settings/notification-settings`, `/settings/permissions`, `/settings/service-catalog`, `/settings/client-portal`, `/settings/integrations`, `/settings/audit`, `/settings/twilio` — real page components under `pages/settings/`.

---

## Checklists

| Route path | Currently rendered component | Backend API | Suggested page component | Suggested API client | Action | Priority |
|------------|------------------------------|-------------|--------------------------|----------------------|--------|----------|
| `/checklists` (SAP root) | `PlaceholderPage` | Partial | Redirect → `/settings/checklist-master` | `api/checklists.ts` | Redirect | Low |
| `/checklists/country-wise` | `PlaceholderPage` | No | `CountryWiseChecklistsPage` | `api/checklists.ts` (extend) | Implement or redirect → settings | Low |
| `/checklists/service-wise` | `PlaceholderPage` | No | `ServiceWiseChecklistsPage` | `api/checklists.ts` (extend) | Implement or redirect → settings | Low |
| `/checklists/versions` | `PlaceholderPage` | No — no versioning API | `ChecklistVersionsPage` | `api/checklists.ts` (extend) | Implement | Medium |
| `/checklists/assign` | `PlaceholderPage` | Yes — checklist assignments | `AssignChecklistPage` | `api/checklistAssignments.ts` | Implement | High |
| `/checklists/progress` | `PlaceholderPage` | Partial — assignment item progress | `ChecklistProgressPage` | `api/checklistAssignments.ts` | Implement | Medium |
| `/checklists/required-documents` | `PlaceholderPage` | Partial — service required docs | Redirect → service catalog tab | `api/services.ts` | Redirect | Low |
| `/checklists/completed-pending` | `PlaceholderPage` | Partial — assignment statuses | `CompletedPendingChecklistsPage` | `api/checklistAssignments.ts` | Implement | Medium |
| `/checklists/master` | Redirect → `/settings/checklist-master` | Yes | — | — | Redirect (keep) | — |

---

## Meetings

| Route path | Currently rendered component | Backend API | Suggested page component | Suggested API client | Action | Priority |
|------------|------------------------------|-------------|--------------------------|----------------------|--------|----------|
| `/meetings/new` (SAP) | `PlaceholderPage` | Yes — meetings create in `MeetingsPage` tabs | Redirect → `/calendar/meetings` (Schedule tab) | `api/meetings.ts` | Redirect | Low |
| `/meetings/agenda-templates` (SAP) | `PlaceholderPage` | Yes — agenda templates in meetings API | `AgendaTemplatesPage` or meetings sub-tab | `api/meetings.ts` | Implement | Medium |
| `/meetings/minutes` (SAP) | `PlaceholderPage` | Yes — MoM in meetings API | `MinutesPage` or MoM tab | `api/meetings.ts` | Implement | Medium |
| `/meetings/action-items` (SAP) | `PlaceholderPage` | Partial — follow-ups / tasks linkage | `MeetingActionItemsPage` | `api/meetings.ts`, `api/tasks.ts` | Implement | Medium |

**Notes:** `/calendar/meetings` → **`MeetingsPage`** (implemented).

---

## Reports

Sidebar report category routes (`/reports/task`, `/services`, `/billing`, etc.) are **not route placeholders** — they render **`ReportCategoryPage`** via `reportCategories` in `implementedPaths`.

SAP GUI uses different paths that **are** placeholders:

| Route path | Currently rendered component | Backend API | Suggested page component | Suggested API client | Action | Priority |
|------------|------------------------------|-------------|--------------------------|----------------------|--------|----------|
| `/reports` (SAP default) | `ReportsOverviewPage` when hit via sidebar; SAP nav may treat as unimplemented | Yes — reports run/export | — (overview implemented) | `api/reports.ts` | Align SAP defaultRoute with `/reports` | Low |
| `/reports/leads` (SAP) | `PlaceholderPage` | Yes — marketing presets | Redirect → `/reports/marketing` | `api/reports.ts` | Redirect | Low |
| `/reports/clients` (SAP) | `PlaceholderPage` | Yes — customer presets | Redirect → `/reports/customer` | `api/reports.ts` | Redirect | Low |
| `/reports/finance` (SAP) | `PlaceholderPage` | Partial — billing presets | Redirect → `/reports/billing` | `api/reports.ts` | Redirect | Low |
| `/reports/operations` (SAP) | `PlaceholderPage` | Partial — task/workflow presets | Redirect → `/reports/task` | `api/reports.ts` | Redirect | Low |
| `/reports/services` (SAP) | `PlaceholderPage` | Yes | Redirect → `/reports/services` (same path — wire SAP registry) | `api/reports.ts` | Fix `implementedRoutes.ts` | Low |
| `/reports/hrms` (SAP) | `PlaceholderPage` | Yes | Redirect → `/reports/hrms` (same path — wire SAP registry) | `api/reports.ts` | Fix `implementedRoutes.ts` | Low |

### Report content gaps (implemented routes, unavailable presets)

These routes work but show “coming soon” for some presets (`reports/presets.go`):

| Route | Preset IDs unavailable | Action | Priority |
|-------|------------------------|--------|----------|
| `/reports/timesheet` | `weekly_timesheet`, `monthly_timesheet` | Implement runners (HRMS timesheets) | Medium |
| `/reports/payroll` | `payroll_summary`, `salary_register` | Implement runners (HRMS payroll) | Medium |
| `/reports/documents` | `expiring_documents` | Implement after vault expiry tracking | Medium |

---

## RegMate

| Route path | Currently rendered component | Backend API | Suggested page component | Suggested API client | Action | Priority |
|------------|------------------------------|-------------|--------------------------|----------------------|--------|----------|
| `/reg-mate` | `PlaceholderPage` ("RegMate") | No | `RegMatePage` | New `api/regMate.ts` | Keep stub until product spec; **Remove** from quick nav or mark planned | Low |

**Notes:** Listed in `navigation.ts` and `topbarQuickNav.ts`. No backend module.

---

## Visitors

| Route path | Currently rendered component | Backend API | Suggested page component | Suggested API client | Action | Priority |
|------------|------------------------------|-------------|--------------------------|----------------------|--------|----------|
| `/visitors` | `PlaceholderPage` ("Visitors") | No | `VisitorsPage` | New `api/visitors.ts` | Keep stub; **Remove** from quick nav until spec | Low |

**Notes:** Explicit route in `routes.tsx`. Incorrectly listed in `implementedRoutes.ts` EXACT set (shell thinks implemented; still renders placeholder).

---

## Operations

| Route path | Currently rendered component | Backend API | Suggested page component | Suggested API client | Action | Priority |
|------------|------------------------------|-------------|--------------------------|----------------------|--------|----------|
| `/operations/new` | Redirect → `/operations/active-works` | Yes — create via modal on list | — | `api/operations.ts` | Redirect (keep) | — |

### Operations routes implemented (not placeholders)

| Route path | Component |
|------------|-----------|
| `/operations/active-works` | `OperationsPage` |
| `/operations/client-workflows` | `OperationsPage` (view) |
| `/operations/assigned-checklists` | `OperationsPage` (view) |
| `/operations/task-board` | `OperationsPage` (view) |
| `/operations/due-dates` | `OperationsPage` (view) |
| `/operations/work-status` | `OperationsPage` (view) |
| `/operations/work-allocation` | `WorkAllocationPlannerPage` |
| `/operations/employee-assignments` | `EmployeeAssignmentsPage` |
| `/operations/internal-notes` | `OperationsInternalNotesPage` |
| `/operations/:operationId` | `OperationDetailPage` |

**Notes:** SAP dept lists same implemented paths. Employee assignments and internal notes use dedicated APIs under `api/operations.ts`.

---

## Cross-cutting fixes (recommended before page work)

1. **Migration blockers:** Add `workflow_templates`, `compliance_filings` migrations before implementing Settings → Workflow Templates or Compliance pages.
2. **`implementedRoutes.ts` drift:** `/visitors` is in EXACT_IMPLEMENTED_ROUTES but renders `PlaceholderPage`; several SAP report paths duplicate sidebar paths — sync registry with `routes.tsx`.
3. **`/settings/billing`:** Remove from “implemented” mental model until `BillingInvoiceSettingsPage` is replaced.
4. **Nav deduplication:** Many SAP vs sidebar vs settings paths are duplicates — prefer **Redirect** actions above to reduce placeholder surface without new UI.

---

## Suggested implementation phases

| Phase | Modules | Focus |
|-------|---------|-------|
| **P0** | Compliance, Client Portal, Checklists assign, Settings billing/workflow | Migrations + high-value admin flows |
| **P1** | Master Data lookups, Communication shared inbox, Approvals views, Documents filtered vault | Backend exists; wire UI |
| **P2** | Calendar due dates/reminders, Meetings SAP sub-routes, Operations employee assignments | Medium priority |
| **P3** | Settings security/integrations/backup, RegMate, Visitors | Low / planned product areas |

---

## Regenerate this document

```bash
cd frontend
node scripts/generate-route-inventory.mjs
```

Then reconcile output with `routes.tsx` `implementedPaths` / `settingsImplementedPaths` — the inventory script marks some **implemented** sidebar report paths as placeholders when only literal path matching is used; this document uses `routes.tsx` as the final authority for Staff CRM routing.
