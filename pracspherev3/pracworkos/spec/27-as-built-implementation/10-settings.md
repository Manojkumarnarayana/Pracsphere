# Settings As Built

Status: As-built (SPEC-033, 2026-10-08)

## Purpose and Source of Truth

The Settings section (`/settings`, sidebar footer) is the organization administration area. It combines views over existing identity data (organization, members, roles, teams, workspaces, sessions, audit events) with 24 new organization-scoped registers (profile, holidays, departments, modules, automations, integrations, notification rules, security policies, billing, system settings and more).

| Concern | Code |
|---|---|
| Backend package | `backend/app/modules/settings_screens/` (`models.py`, `resources.py`, `router.py`, `schemas.py`, `views.py`, `service_core.py`, `service_people.py`, `service_ops.py`, `constants.py`) |
| Migration | `backend/migrations/versions/20261008_settings_screens.py` (`settings_0001`, down_revision `20260927_0030`; 24 tables) |
| Frontend | `frontend/web/src/domains/settings/` (`index.ts`, 11 pages, `api.ts`, `shared.tsx`, `settings.css`) |
| Section tabs | `frontend/web/src/domains/sections.ts` (`settings`) |
| Tests | `backend/tests/test_settings_screens.py` |
| Audit doc | `docs/mockscreen-wiring/settings.md` (consistent with code except where noted below) |

## Scope Model (organization vs workspace)

Organization scoped. Routes use `organization_scope_ref` (active organization from `X-Organization-ID`, else primary organization), prefix `/api/v1/settings`, and authorization with organization scope. All tables use `OrganizationScreenMixin` (`organization_id NOT NULL`, RLS). `settings_workspace_profiles` carries `workspace_id` as a real link (one profile per workspace). Users, roles, teams, sessions, audit events, workspaces and the organization row are read from `identity_access` and `security_compliance`; only the new registers below are written to new tables.

## Screens and Routes

Registered in `domains/settings/index.ts`; tab keys equal the defaults in `sections.ts`. URL shape `/settings/<tab>/<subSection>`. Every page is wrapped by a shared helper that calls `POST /settings/bootstrap` automatically when `GET /settings/overview` reports `needs_bootstrap` (no modules seeded yet).

| Tab key | Label | What it shows (sub-sections) |
|---|---|---|
| overview | Overview | KPI cards (organization name, active users with pending invitations, workspaces, installed modules, security score) and ten section cards with deep links into tabs and sub-sections |
| organization | Organization | Sections: Organization Profile, Branding & Logo, Business Details (GSTIN, PAN, IEC, TAN), Addresses, Contact Details, Localization, Time Zone/Date/Language, Currency & Financial Year, Working Days & Holidays (holiday CRUD) |
| users-access | Users & Access | Sub-nav: Users, Invite Users, Teams, Departments, Roles, Permissions, Login History, Access Logs, Deactivated Users; disabled (inert) entries: Permission Sets, Workspace Access, Module Access, Delegation. KPI cards (total, active, pending invitations, deactivated), filters (search, role, department, status), user detail panel (Details, Permissions, Activity), role distribution donut |
| workspaces | Workspaces | Sub-nav: Workspace List, Create Workspace, Workspace Details, Members, Modules, Default Workspace, Templates, Visibility, Archive; KPIs (total, active, default, archived); detail panel; create drawer posts to `/identity/workspaces` then saves the profile |
| modules | Modules | Module Manager (KPIs: total, enabled, custom configurations, disabled; filters; detail panel; enable/disable) and one configuration page per module at `/settings/modules/<module_key>` |
| automation | Automation | Sub-nav by rule type: Workflow Rules, Automation Rules, Triggers & Actions, Scheduled Jobs, Recurring, Assignment, Escalation, Reminder, SLA, Email, Templates, Execution History; KPIs (total, active, paused, failed); create drawer, Run now, toggle, use template |
| integrations | Integrations | Categories: Email, Calendar, Cloud Storage, Communication, Accounting/Finance, Webhooks/API/OAuth; Connected Apps; Integration Logs; connect drawer from the catalog; Sync Now, Disconnect, Reconnect |
| notifications | Notifications | Rule matrix (in-app, email, push, priority), Mentions & Assignments, Due-Date, SLA, Approval, Recurring alerts, Digest & Summary, Do Not Disturb, Send Test, Reset |
| security | Security | Left nav of 13 policy categories, policy register, IP rules, device sessions with revoke, audit logs; KPIs (total users, 2FA enabled with percent, active sessions, blocked IPs) |
| billing | Billing | Subscription Plan, Usage & Limits, Seats, Add-ons, Invoices (download as text), Payment Methods, Billing Details, Tax/GST Details, Billing History |
| system | System | General Settings, Naming & Numbering, Custom Fields, Tags, Statuses, Priorities, Date/Time, Import/Export, Backups, Maintenance, System Logs, Feature Flags, Data Management; System Health; Create Backup |

## Entities

All tables are `OrganizationScreenMixin` tables created with `screen_table` (id, timestamps, `version`, soft delete, audit columns, `organization_id`). Status and kind columns are strings validated by schema `Literal` types, not DB check constraints.

| Table | Key columns | Enums, constraints |
|---|---|---|
| `settings_org_profiles` | short_name, legal_entity_type, registration_number, industry, company_size, website, email, phones, tagline, description, logo_url, brand_color, date_format, time_format, language, currency, financial_year_start_month (default 4), working_days (default MON-FRI), gstin, pan, iec, tan, addresses (JSON list) | unique per organization; time_format 12h/24h; working days MON..SUN; tagline max 100, description max 500 (request schema) |
| `settings_holidays` | name, holiday_date, kind, notes | kind PUBLIC, COMPANY, OPTIONAL (UI); index (organization_id, holiday_date) |
| `settings_departments` | name, code, description, head_user_id, status | status ACTIVE/INACTIVE |
| `settings_user_profiles` | user_id, department_id, job_title, phone, reporting_to_user_id, notes | unique (organization_id, user_id) |
| `settings_workspace_profiles` | workspace_id, visibility (default PRIVATE), is_default, category (BUSINESS/PERSONAL), description, template_id, module_keys | unique (organization_id, workspace_id); visibility PRIVATE/ORGANIZATION/PUBLIC |
| `settings_workspace_templates` | name, category, description, default_visibility, module_keys, role_keys, status | status ACTIVE/DRAFT/ARCHIVED |
| `settings_modules` | module_key, name, category, description, status, visibility, owner, module_version, default_roles, linked_workflows, default_templates, fields_configured, custom_config, config (JSON) | unique (organization_id, module_key); status ENABLED/CONFIGURED/BETA/DISABLED |
| `settings_automations` | name, automation_type, trigger, description, status, enabled, actions, conditions, schedule, last_run_at, next_run_at, last_run_status, run_count, template_id | status ACTIVE/PAUSED/FAILED/DRAFT; index (organization_id, status) |
| `settings_automation_runs` | automation_id, status, started_at, finished_at, message, trigger_source | status SUCCESS/FAILED/SKIPPED; index (organization_id, automation_id) |
| `settings_automation_templates` | name, automation_type, trigger, description, actions, category | |
| `settings_integrations` | provider, name, category, status, connected_account, owner, sync_direction, scopes, last_sync_at, next_sync_at, connected_at, items_synced, error_count, config | status CONNECTED/ACTIVE_SYNC/FAILED/DISCONNECTED/PENDING; sync direction ONE_WAY/TWO_WAY; index (organization_id, category) |
| `settings_integration_logs` | integration_id, event, status, message, occurred_at | status INFO/SUCCESS/ERROR |
| `settings_notification_rules` | type_key, label, description, category, in_app, email, push, priority, enabled, sort_order | unique (organization_id, type_key) |
| `settings_notification_config` | approval_enabled/channels/escalation/recipients, dnd_enabled, quiet_start/end, dnd_weekends, dnd_allow_critical, digest_enabled/frequency/time/content | singleton per organization |
| `settings_security_policies` | setting_key, name, category, description, status, value (JSON), sort_order | unique (organization_id, setting_key); status ENABLED/DISABLED |
| `settings_ip_rules` | cidr, action, note, expires_at, status | action BLOCK/ALLOW; status ACTIVE/EXPIRED |
| `settings_billing_accounts` | plan_key, plan_name, status, price_amount, currency, billing_cycle, seat/storage/automation/api limits, storage_used_gb, api_calls_used, current_cycle_amount, next_billing_date, features, billing and tax detail columns | singleton per organization; status ACTIVE/TRIAL/PAST_DUE/CANCELLED |
| `settings_invoices` | invoice_number, period_start/end, amount, currency, status, issued_on, paid_on, notes | unique (organization_id, invoice_number); status PAID/PENDING/OVERDUE/VOID (UI) |
| `settings_payment_methods` | kind, label, last4, expiry, is_default, status | label and last 4 digits only |
| `settings_addons` | name, description, unit_price, currency, quantity, status | status ACTIVE/CANCELLED (UI) |
| `settings_system_settings` | setting_key, name, category, description, value_text (max 1000), status, sort_order | unique (organization_id, setting_key) |
| `settings_custom_fields` | entity, name, field_type, required, options, status | entity CLIENT/PROJECT/TICKET/JOB/TASK/OTHER; type TEXT/NUMBER/DATE/SELECT/BOOLEAN (UI) |
| `settings_tags` | name, color, description, status | |
| `settings_backups` | name, kind, status, size_mb, started_at, completed_at, schedule, notes | kind MANUAL/SCHEDULED; status REQUESTED default |

### Seeded defaults (`POST /settings/bootstrap`, idempotent, per organization)

| Seeded data | Content |
|---|---|
| Modules | 9: projects, service-tickets, jobs, tasks, recurring, approvals, reports, service-catalog, job-cards (all ENABLED) |
| Notification rules | 8: mentions, task_assignments, due_date_reminders, sla_breach_alerts, approval_requests, recurring_task_alerts, comments_replies, daily_summary |
| Security policies | 13, one per category: Password Policy, Authentication, 2FA, SSO, Session Management, Device Sessions, IP Restrictions, Trusted Devices, API Keys, Security Events, Audit Logs, Data Retention, Data Export Controls (SSO, IP ranges and export permissions start DISABLED) |
| System settings | 13 across the system categories (company name = organization name) |
| Automation templates | 8 (assign ticket, client onboarding, invoice reminder, SLA breach alert, welcome email, escalate high priority, monthly report, project status update) |
| Singletons | notification config, organization profile, billing account (from the organization entitlement plan: starter/pro/enterprise) |
| Workspace profiles | one per workspace; the first OFFICE workspace becomes default if none is set; category BUSINESS for OFFICE, LEGAL_COMPLIANCE, BANKING, FINANCE, else PERSONAL |

Plan catalog (code constant): starter (price 0, 5 seats, 5 GB), pro (12000, 50 seats, 100 GB), enterprise (60000, 500 seats, 1000 GB). Integration catalog: 14 providers (Gmail, Zoho Mail, Outlook, Google/Microsoft Calendar, Google Drive, OneDrive, Slack, Teams, Tally, QuickBooks, Webhooks, Public API, OAuth Clients).

## API Endpoints

Prefix `/api/v1/settings`. CRUD kit resources give list, create, `GET /stats`, get, PATCH, DELETE (soft), `POST /{id}/restore`: `holidays`, `departments`, `workspace-templates`, `modules`, `automations`, `automation-runs`, `automation-templates`, `integrations`, `integration-logs`, `notification-rules`, `security-policies`, `ip-rules`, `invoices`, `payment-methods`, `addons`, `system-settings`, `custom-fields`, `tags`, `backups`. Their keys are `organization.settings_<resource>.read|create|update|delete|manage` (reads `.read`, writes `.manage`); resource names are the singular snake_case of the path (`holiday`, `department`, `workspace_template`, `module`, `automation`, `automation_run`, `automation_template`, `integration`, `integration_log`, `notification_rule`, `security_policy`, `ip_rule`, `invoice`, `payment_method`, `addon`, `system_setting`, `custom_field`, `tag`, `backup`).

| Method and path | Behaviour | Key |
|---|---|---|
| `GET /overview`, `POST /bootstrap` | overview aggregate and `needs_bootstrap`; bootstrap seeds defaults | `settings_overview.read` / `.manage` |
| `GET/PUT /organization/profile` | profile merges `organizations` row (name, legal_name, timezone) with `settings_org_profiles`; PUT writes name and timezone to `organizations`, the rest to the profile; unsaved profile is returned from defaults without writing | `settings_org_profile.read/manage` |
| `GET /users` (`q, role_id, department_id, status, limit, offset`), `/users/summary`, `/users/roles`, `/users/teams`, `/users/permissions`, `GET /users/{id}` | views over organization memberships, role assignments, auth sessions, workspace memberships | `organization.member.read` |
| `POST /users/invite` | creates a user stub if the email is new and an `INVITED` organization membership; optional role, department, job title, phone; 409 `ORGANIZATION_MEMBERSHIP_EXISTS` | `organization.member.manage` |
| `PUT /users/{id}/profile` | upserts `settings_user_profiles`; `role_id` revokes the current organization role assignments and grants the new role (must be an ORGANIZATION-scope role of the organization or a system role) | `organization.member.manage` |
| `POST /users/{id}/status` | body status ACTIVE, SUSPENDED or REVOKED on the membership; 409 `OWNER_PROTECTED`, 409 `SELF_DEACTIVATION` | `organization.member.manage` |
| `GET /workspaces`, `/workspaces/summary`, `/workspaces/{id}`, `/workspaces/{id}/members` | list filters `q, workspace_type, visibility, status`; counts, member preview, role count, enabled modules | `settings_workspace.read` |
| `PUT /workspaces/{id}/profile`, `POST /workspaces/{id}/archive|restore|make-default` | archive sets `workspaces.status=ARCHIVED`; archiving the default is 409 `DEFAULT_WORKSPACE_PROTECTED`; default must be ACTIVE (409 `WORKSPACE_ARCHIVED`) and unsets the previous default | `settings_workspace.manage` |
| `GET /automations/summary`, `GET /automations/{id}/runs` | counts by status; run history | `settings_automation.read`, `settings_automation_run.read` |
| `POST /automations/{id}/run`, `/toggle` (`{enabled}`), `POST /automation-templates/{id}/use` | run: creates a run already marked SUCCESS, `run_count`+1; 409 `AUTOMATION_NOT_ACTIVE` if DRAFT; toggle sets enabled and status ACTIVE/PAUSED; template use creates a DRAFT, disabled automation | `settings_automation.manage` |
| `GET /integrations/summary`, `/integrations/catalog`, `/integrations/{id}/logs` | | `settings_integration.read`, `settings_integration_log.read` |
| `POST /integrations/connect`, `/integrations/{id}/disconnect|reconnect|sync` | connect: status CONNECTED, next sync +45 min, log row; 422 unknown provider; 409 already connected; sync: 409 `INTEGRATION_NOT_CONNECTED` if DISCONNECTED/PENDING | `settings_integration.manage` |
| `GET/PUT /notification-config`, `POST /notification-rules/reset`, `POST /notification-config/test` | test writes an audit event and returns `queued: true` | `settings_notification_config.read/manage`, `settings_notification_rule.manage` |
| `GET /security/summary`, `/security/sessions`, `POST /security/sessions/{id}/revoke`, `GET /audit-events` | KPIs from memberships, `users.mfa_enrolled`, `auth_sessions`, active block rules; revoke stamps `revoked_at`; audit events filtered to organization members or workspaces | `settings_security.read/manage`, `settings_audit.read` |
| `GET/PUT /billing/account`, `GET /billing/plans`, `GET /billing/usage`, `POST /billing/change-plan`, `GET /invoices/{id}/download` | change plan copies plan limits into the account; 409 `PLAN_SEAT_LIMIT` if active seats exceed the target plan; download returns a text file | `settings_billing_account.read/manage`, `settings_invoice.read` |
| `GET /system/summary`, `/system/health`, `POST /backups/create` | health = DB ping and last backup; create records a manual REQUESTED backup | `settings_system_setting.read`, `settings_backup.manage` |

Migration grants: member-readable resources (all organization members get `.read`; admins get all actions): `settings_overview, settings_org_profile, settings_holiday, settings_department, settings_workspace_template, settings_module, settings_user, settings_workspace, settings_workspace_profile`. Admin-only (organization_admin and workspace_admin/manager, no member grant): `settings_user_profile`, automation, integration, notification, security policy, IP rule, billing account, invoice, payment method, addon, system setting, custom field, tag, backup, `settings_audit`, `settings_security`. The `settings_user` keys are registered but the user endpoints authorize with the existing `organization.member.read|manage` keys.

## Business Rules

| Rule | Detail |
|---|---|
| Per-organization defaults | the registers hold product defaults copied per organization on first use; all values are editable and persisted per organization |
| Role display | a user's role is the highest-ranked active ORGANIZATION-scope assignment (order: organization_owner, organization_admin, organization_manager, organization_member); no assignment shows "Owner" for owners, else "Member" |
| User status mapping | UI "Deactivated" = membership `SUSPENDED`; ACTIVE users count as seats; the organization owner and the caller cannot be deactivated |
| Invitations | no email is sent; the invited person has an `INVITED` membership only |
| Security score | `policies_enabled / policies_total` as a rounded percent (null when no policies); 2FA percent = active members with `mfa_enrolled` / active members |
| Seat guard | plan change fails when active organization memberships exceed the plan seat limit; yearly cycle price = monthly price x 12; next billing date = today +30 or +365 days for paid plans |
| Singletons | organization profile, notification config and billing account are unique per organization; billing account is created from the organization entitlement on bootstrap or first change |
| Automation state | toggling off sets PAUSED; "run" records an immediate SUCCESS run without executing anything |
| Audit | profile, user, workspace, automation, integration, security, billing, backup actions call `record_audit_event` with `organization.settings_*` event types |

## Known Gaps and Partial Areas

| Area | Status (verified in code) |
|---|---|
| Enforcement | nothing outside `settings_screens` reads these registers: security policies, IP rules, module enable/disable, workspace visibility and `module_keys`, notification rules and config, naming formats and system settings do not change authentication, navigation, workspace tabs, notifications or numbering. The enforced policy remains `organization_security_policies` via `/organizations/{id}/security-policy` |
| Billing | `change-plan` updates only `settings_billing_accounts`; it does not update `organization_entitlements` or `organizations.plan_key`; no payment processing; invoices are manual records; payment methods store label and last 4 digits |
| Automation and integrations | no executor or OAuth handshake: "Run now" records SUCCESS, connect/sync record state, status and log rows |
| Backups | "Create Backup" records a REQUESTED row; nothing produces a backup file |
| Notification test | audit event only; no delivery |
| Users & Access | Permission Sets, Workspace Access, Module Access and Delegation are disabled entries; no reset-password flow; team creation is not in the UI (teams are listed, created through `/organizations/{id}/teams`); suspending a membership does not revoke its sessions |
| Workspaces | no separate "Workspace Roles" sub-section (role count only); creating a workspace still goes through `/identity/workspaces` |
| System | no Import Data flow; Import/Export category lists settings only |
| Bootstrap | the Settings pages call bootstrap automatically; it needs `settings_overview.manage`, so a non-admin opening Settings first on a fresh organization sees empty registers |
| Audit doc vs code | the decisions and skipped list in `docs/mockscreen-wiring/settings.md` match the code; the doc's "billing account from the organization entitlement" is only a one-time seed on bootstrap |

## Deviations From Earlier Specs

| Earlier spec | Software does instead |
|---|---|
| `spec/03-identity-access/16-invitations-and-onboarding.md` | invite creates an `INVITED` organization membership and, for a new email, a user stub with no token, expiry, email or acceptance flow in Settings |
| `spec/03-identity-access/12-admin-and-privileged-access.md`, `05-role-model.md`, `06-permission-model.md` | Settings can change a user's single organization role and lists permissions read-only; custom role creation, permission sets, privileged-access workflows and delegation are not in the UI |
| `spec/03-identity-access/04-team-model.md` | teams are listed in Settings; departments are a new Settings register unrelated to teams |
| `spec/03-identity-access/17-deprovisioning-and-access-revocation.md` | Settings deactivation changes membership status only (SUSPENDED/REVOKED); no session revocation, reassignment or access review |
| `spec/03-identity-access/03-session-and-device-model.md` | Settings can list sessions across organization members and revoke them one by one; no trusted-device or concurrent-session limit enforcement despite the register entries |
| `spec/22-security-privacy-audit-compliance/` (policy enforcement) | policy register entries (password length, session timeout, SSO, IP ranges, retention) are descriptive records, not enforced rules |
| `spec/00-foundation/06-workspace-model.md` | Settings adds profile data (visibility PRIVATE/ORGANIZATION/PUBLIC, default workspace, template, module keys) outside the `workspaces` table; archive uses `workspaces.status` |
| `spec/25-enterprise-tenancy-rbac/` (organization-scope authorization) | applied: all Settings authorization is organization scope with default grants to organization admin (all) and organization member (read on 9 member-readable resources) |
| `spec/05-office/advanced/09-office-settings.md` | organization-level System Settings (naming formats, statuses, priorities) are separate from the Office workspace Settings register (`08-office-tabs.md`); neither feeds the numbering code |
