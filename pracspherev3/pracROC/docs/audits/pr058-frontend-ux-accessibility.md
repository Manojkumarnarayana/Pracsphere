# PracROC PR-058 Frontend UX & Accessibility Audit

Generated: 2026-10-31T15:15:17.369362+00:00

Overall status: **PASS_WITH_REVIEW**

## Severity Summary

- Critical: 0
- High: 0
- Medium: 8
- Low: 127
- Info: 0

- TSX files scanned: 310
- Hash routes inventoried: 128

## Findings

### LOW - ERROR_STATE

Path: `frontend/src/App.tsx`

Async page has no obvious error-state marker.

### LOW - LOADING_STATE

Path: `frontend/src/components/command-palette/CommandPalette.tsx`

Async page has no obvious loading-state marker.

### LOW - LOADING_STATE

Path: `frontend/src/components/navigation/Sidebar.tsx`

Async page has no obvious loading-state marker.

### LOW - RESPONSIVE

Path: `frontend/src/components/ui/NotFoundCard.tsx`

Large fixed width detected without obvious overflow handling.

Evidence: `maxWidth: 640`

### LOW - ERROR_STATE

Path: `frontend/src/features/auth/AuthBootstrap.tsx`

Async page has no obvious error-state marker.

### LOW - ERROR_STATE

Path: `frontend/src/features/auth/useSilentRefresh.test.tsx`

Async page has no obvious error-state marker.

### LOW - RAW_IDENTIFIER

Path: `frontend/src/features/company-masters/JsonImportDrawer.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - LOADING_STATE

Path: `frontend/src/features/company-masters/MasterGroupView.tsx`

Async page has no obvious loading-state marker.

### LOW - LOADING_STATE

Path: `frontend/src/features/company-workspace/CompanyWorkspaceContext.tsx`

Async page has no obvious loading-state marker.

### LOW - LOADING_STATE

Path: `frontend/src/features/company-workspace/SavedIndicator.tsx`

Async page has no obvious loading-state marker.

### LOW - LOADING_STATE

Path: `frontend/src/features/company-workspace/components/WorkspaceBell.tsx`

Async page has no obvious loading-state marker.

### LOW - RAW_IDENTIFIER

Path: `frontend/src/features/company-workspace/components/WorkspaceBell.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/features/company-workspace/components/WorkspaceCommandPalette.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/ai-compliance/AiComplianceDashboardPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/ai-compliance/AiComplianceSessionPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/ai-drafting/AiDraftReviewPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/ai-drafting/AiDraftingDashboardPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/ai-extraction/AiExtractionDashboardPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/ai-form-checker/AiFormCheckReviewPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/ai-form-checker/AiFormCheckerDashboardPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - LOADING_STATE

Path: `frontend/src/pages/annual-filing/AnnualFilingDashboardPage.tsx`

Async page has no obvious loading-state marker.

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/annual-filing/AnnualFilingDashboardPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/annual-filing/AnnualFilingWorkspacePage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - ERROR_STATE

Path: `frontend/src/pages/auth/AcceptInvitationPage.test.tsx`

Async page has no obvious error-state marker.

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/billing/BillingDashboardPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - TABLE

Path: `frontend/src/pages/billing/BillingInvoiceDetailsPage.tsx`

Table component without obvious rowKey.

Evidence: `tables=8 rowKey=2`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/billing/BillingInvoiceDetailsPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.entity_id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/billing/InvoicesPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### MEDIUM - SEMANTICS

Path: `frontend/src/pages/client-portal/ClientPortalDashboardPage.tsx`

Clickable div/span detected; review keyboard accessibility.

Evidence: `<span onClick=`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/client-portal/ClientPortalDashboardPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/client-portal/ClientPortalUserDetailsPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.entity_id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/client-portal/components/portalShared.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/clients/ClientDetailsPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/clients/ClientEngagementsPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.client_id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/clients/ClientsPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/clients/ContactsPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.client_id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/communications/CommunicationsDashboardPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.thread_id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/dashboard/DashboardPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/directors/AppointmentWorkflowPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/directors/DirectorDetailsPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - ERROR_STATE

Path: `frontend/src/pages/directors/components/PersonLinkPanel.test.tsx`

Async page has no obvious error-state marker.

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/documents/DocumentDetailsPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.entity_id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/documents/DocumentsDashboardPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/documents/DocumentsPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - ERROR_STATE

Path: `frontend/src/pages/documents/components/LinkedRecordSelect.tsx`

Async page has no obvious error-state marker.

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/dsc/DscDashboardPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/dsc/DscRegisterPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/dsc/DscUsageHistoryPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.dsc_id}`

### LOW - ERROR_STATE

Path: `frontend/src/pages/entities/CompanyMasterPage.test.tsx`

Async page has no obvious error-state marker.

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/entities/CompanyMasterPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/entities/EntitiesPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.client_id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/entities/EntityDetailsPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/entities/LlpMasterIndexPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.entity_id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/entities/McaDataComparisonPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/event-filing/EventFilingDashboardPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/event-filing/EventFilingWorkspacePage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - ERROR_STATE

Path: `frontend/src/pages/event-filing/components/workOrderComponents.test.tsx`

Async page has no obvious error-state marker.

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/filing-references/SrnDetailsPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - LOADING_STATE

Path: `frontend/src/pages/filings/FilingRegisterPage.tsx`

Async page has no obvious loading-state marker.

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/filings/FilingRegisterPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.entity_id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/filings/ResubmissionWorkspacePage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/financial-statements/FinancialStatementDetailsPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.xbrl_workspace_id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/financial-statements/FinancialStatementsDashboardPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/financial-years/FinancialYearWorkspacePage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/financial-years/FinancialYearsPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - TABLE

Path: `frontend/src/pages/fixed-assets/DepreciationPage.tsx`

Table component without obvious rowKey.

Evidence: `tables=10 rowKey=1`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/fixed-assets/FixedAssetDetailsPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{event.id}`

### LOW - TABLE

Path: `frontend/src/pages/fixed-assets/FixedAssetsDashboardPage.tsx`

Table component without obvious rowKey.

Evidence: `tables=7 rowKey=1`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/incorporation/IncorporationsPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### MEDIUM - FORM_LABEL

Path: `frontend/src/pages/incorporation/components/DocumentsPanel.tsx`

Input lacks obvious accessible-name marker.

Evidence: `<input ref={input} type="file" accept={rules?.extensions.join(',')} onChange={(event) =>`

### MEDIUM - FORM_LABEL

Path: `frontend/src/pages/incorporation/components/ImportModal.tsx`

Input lacks obvious accessible-name marker.

Evidence: `<input type="file" accept=".xlsx" onChange={(event) =>`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/incorporation/components/IncorporationBanner.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - ERROR_STATE

Path: `frontend/src/pages/incorporation-import/IncorporationImportButton.test.tsx`

Async page has no obvious error-state marker.

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/incorporation-import/IncorporationImportReviewPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.document_id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/llp-compliance/LlpAnnualFilingPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.entity_id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/llp-compliance/LlpComplianceDashboardPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/mca/FormLibraryPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/mca/FormPreparationPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/mca/McaRocDashboardPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.entity_id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/mca-integration/McaSyncDetailsPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/mca-intelligence/CompanyMasterLookupPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.person_id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/mca-intelligence/PublicDocumentsReportPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/meetings/MeetingDetailsPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/meetings/MeetingsDashboardPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/meetings/components/MeetingRegister.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/observability/ObservabilityDashboardPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/observability/ObservabilityServiceDetailsPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - ERROR_STATE

Path: `frontend/src/pages/plugin/PluginConnectionPage.test.tsx`

Async page has no obvious error-state marker.

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/production-readiness/ProductionReadinessDashboardPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - ERROR_STATE

Path: `frontend/src/pages/production-readiness/ProductionReadinessDetailsPage.tsx`

Async page has no obvious error-state marker.

### LOW - RESPONSIVE

Path: `frontend/src/pages/production-readiness/ProductionReadinessDetailsPage.tsx`

Large fixed width detected without obvious overflow handling.

Evidence: `maxWidth: 1450`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/professionals/ProfessionalsPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### MEDIUM - FORM_LABEL

Path: `frontend/src/pages/professionals/components/ImportProfessionalsModal.tsx`

Input lacks obvious accessible-name marker.

Evidence: `<input
              type="file"
              accept=".xlsx,.csv"
              onChange={(event) =>`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/public-documents/PublicDocumentDetailsPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.mca_sync_job_id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/public-documents/PublicDocumentsDashboardPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### MEDIUM - SEMANTICS

Path: `frontend/src/pages/rbac/RbacDashboardPage.tsx`

Clickable div/span detected; review keyboard accessibility.

Evidence: `<span style={{ display: 'inline-flex', gap: 2 }} onClick=`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/registers/Chg7RegisterPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{event.id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/registers/RegistersDashboardPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/regulatory-updates/RegulatoryUpdatesDashboardPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/release-acceptance/ReleaseAcceptanceDashboardPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - ERROR_STATE

Path: `frontend/src/pages/release-acceptance/ReleaseAcceptanceDetailsPage.tsx`

Async page has no obvious error-state marker.

### LOW - RESPONSIVE

Path: `frontend/src/pages/release-acceptance/ReleaseAcceptanceDetailsPage.tsx`

Large fixed width detected without obvious overflow handling.

Evidence: `maxWidth: 1450`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/reports/CompanyWiseMisPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.entity_id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/reports/ReportsDashboardPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - LOADING_STATE

Path: `frontend/src/pages/resolutions/MeetingMinutesPage.tsx`

Async page has no obvious loading-state marker.

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/resolutions/MeetingMinutesPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/resolutions/ResolutionsPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.meeting_id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/schemes/SchemesDashboardPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/security/LoginHistoryPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/security/SecurityDashboardPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/security/SecurityEventDetailsPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/settings/SystemHealthPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{service.id}`

### MEDIUM - SEMANTICS

Path: `frontend/src/pages/settings/TeamsPage.tsx`

Clickable div/span detected; review keyboard accessibility.

Evidence: `<span style={{ display: 'inline-flex', gap: 2 }} onClick=`

### MEDIUM - SEMANTICS

Path: `frontend/src/pages/settings/UsersAccessPage.tsx`

Clickable div/span detected; review keyboard accessibility.

Evidence: `<span style={{ display: 'inline-flex', gap: 2 }} onClick=`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/share-capital/Pas3WorkspacePage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/share-capital/ShareCapitalDashboardPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.event_filing_workspace_id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/share-capital/ShareClassDetailsPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.membership_id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/share-capital/ShareTransfersPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.entity_id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/share-certificates/ShareCertificateDetailsPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.holder_reference_id}`

### LOW - LOADING_STATE

Path: `frontend/src/pages/share-certificates/ShareCertificatesDashboardPage.tsx`

Async page has no obvious loading-state marker.

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/share-certificates/ShareCertificatesDashboardPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - ERROR_STATE

Path: `frontend/src/pages/shareholders/ShareholderDetailsPage.test.tsx`

Async page has no obvious error-state marker.

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/shareholders/ShareholdersPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.shareholder_id}`

### LOW - LOADING_STATE

Path: `frontend/src/pages/shell/GlobalSearchPage.tsx`

Async page has no obvious loading-state marker.

### LOW - LOADING_STATE

Path: `frontend/src/pages/shell/NotificationsPage.tsx`

Async page has no obvious loading-state marker.

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/shell/NotificationsPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - RESPONSIVE

Path: `frontend/src/pages/shell/NotificationsPage.tsx`

Large fixed width detected without obvious overflow handling.

Evidence: `width: 720`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/shell/SelectOrganisationPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/shell/UserProfilePage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/templates/TemplateLibraryPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/validation/FormValidationSummaryPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

### MEDIUM - SEMANTICS

Path: `frontend/src/pages/work/MyWorkPage.tsx`

Clickable div/span detected; review keyboard accessibility.

Evidence: `<div
              className="pr-group-row"
              role="button"
              tabIndex={0}
              aria-expanded={!isCollapsed}
              style={{ color: GROUP_TO`

### LOW - LOADING_STATE

Path: `frontend/src/pages/work/MyWorkPage.tsx`

Async page has no obvious loading-state marker.

### LOW - LOADING_STATE

Path: `frontend/src/pages/work/components/TaskDetailDrawer.tsx`

Async page has no obvious loading-state marker.

### LOW - RAW_IDENTIFIER

Path: `frontend/src/pages/xbrl/XbrlDashboardPage.tsx`

Potential raw UUID/reference rendered directly in UI.

Evidence: `{row.id}`

## Manual Verification Still Required

- keyboard-only navigation
- visible focus indicators
- screen-reader labels and announcements
- color contrast
- mobile/tablet responsive layouts
- zoom at 200%
- form validation messaging
