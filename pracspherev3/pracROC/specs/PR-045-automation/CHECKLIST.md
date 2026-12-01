# PR-045-automation — CHECKLIST.md

## 1. Purpose

Implementation checklist for **PR-045 — Automation Engine**. A box is ticked only where the item was verified
by opening the source file (existence and static content) on 2026-10-03. Runtime items — migrations
applied, tests run, type-check, build, manual smoke, acceptance — stay unticked until someone runs them and
records the result in [ACCEPTANCE.md](ACCEPTANCE.md).

---

## 2. Database and Migration

- [x] Model `AutomationRule` exists (`backend/app/models/automation_rule.py`, table `automation_rules`)
- [x] Model `AutomationRun` exists (`backend/app/models/automation_run.py`, table `automation_runs`)
- [x] Model `AutomationHistory` exists (`backend/app/models/automation_history.py`, table `automation_history`)
- [x] The three models are imported in `backend/app/models/__init__.py`
- [x] Migration `0045_automation` exists with `down_revision = "0044_ai_compliance"`; `0046_integrations` revises it
- [x] Migration creates the three tables with the same columns, types and nullability as the models
- [x] `tenant_id` is non-null, indexed and a foreign key (`CASCADE`) on all three tables
- [x] `entity_id` FK to `entities.id` with `SET NULL`; `rule_id` FKs with `CASCADE`
- [x] Unique constraint `uq_automation_rule_tenant_code` declared in model and migration
- [x] Nine indexes created by the migration (`ix_automation_rules_{tenant_id,entity_id,status,enabled}`, `ix_automation_runs_{tenant_id,rule_id,status}`, `ix_automation_history_{tenant_id,rule_id}`)
- [x] `downgrade()` drops the three tables child-first
- [ ] `ix_automation_rules_status`, `ix_automation_rules_enabled`, `ix_automation_runs_status` declared on the models (drift)
- [ ] Check constraints or lookup tables for vocabulary columns
- [ ] `created_by` / `updated_by` on rules and runs; `actor_user_id` on history
- [ ] History retained when a rule is archived (no cascade); soft-delete instead of hard delete
- [ ] `JSONB` + `config_version` for trigger / action configuration
- [ ] Composite index (`tenant_id`, `created_at`) on `automation_runs`
- [ ] `alembic upgrade head` run and recorded
- [ ] `alembic downgrade 0044_ai_compliance` and re-upgrade run and recorded

---

## 3. Backend

- [x] Schemas exist in `backend/app/schemas/automation.py` (eight classes including `AutomationRunListItem`)
- [x] Router `backend/app/api/v1/automation.py` declares nine routes and two helpers (`require_admin`, `get_rule_or_404`)
- [x] Router is registered in `backend/app/api/router.py` under `settings.api_prefix`
- [x] `rule_code` duplicate maps `IntegrityError` to 409 in `create_rule`
- [x] `entity_id` validated against the tenant on create (400 `Invalid entity`)
- [x] Codes upper-cased on write (`rule_code`, `module_code`, `trigger_type`, `action_type`, `status`, `run_source`, run `status`, `event_type`, `from_status`, `to_status`)
- [x] `AUTOMATION_RULE_CREATED`, `AUTOMATION_RULE_STATUS_CHANGED`, `AUTOMATION_RUN_CREATED` history rows written
- [x] `list_all_runs` joins rules, filters `tenant_id` on both tables, applies `limit` (1–1000) / `offset`
- [x] `backend/app/workers/*` confirmed as one-line placeholders; no module outside the router imports the automation models
- [ ] Trigger / action / status / run-source / run-status / event-type vocabularies enforced (422)
- [ ] Status transition rules; `enabled` / `status` consistency
- [ ] `trigger_config_json` / `action_config_json` parsed and validated per type; schema versioned
- [ ] `schedule_expression` and `timezone` validated; `next_run_at` computed
- [ ] Trigger evaluator (events, status changes, due dates via PR-014 / PR-015, schedules)
- [ ] Action dispatcher with one adapter per action type; webhooks through PR-046
- [ ] Retry policy, escalation, idempotency key per (rule, occurrence)
- [ ] `last_run_at` / `next_run_at` maintained from runs
- [ ] Activate / pause / disable / archive / test / run-now / retry / cancel endpoints
- [ ] Dashboard summary endpoint
- [ ] Pagination on `list_rules`, `list_runs`, `list_history`
- [ ] `PATCH` with explicit `null` for non-null columns rejected with 422
- [ ] Service layer and repository extracted from the router
- [ ] `python -c "import app.main"` run and recorded

---

## 4. Security, Tenancy and Audit

- [x] Every handler depends on `get_tenant_context` and filters `context.tenant.id`
- [x] Mutations guarded by `require_admin` (`owner`, `admin`, `superuser`)
- [x] Reads require tenant membership only
- [x] Error bodies use the platform `detail` + `error{code,message,request_id}` shape (`backend/app/core/exceptions.py`)
- [ ] Permission codes `automation.read` / `automation.manage` defined, seeded and enforced
- [ ] Secrets excluded from `action_config_json` (reference to PR-046 connections only)
- [ ] Payload / error redaction and size caps; manage-only visibility of payloads
- [ ] Webhook egress allow-list, private-range block, signing, rate limit (before any execution)
- [ ] Actor and `event_at` on every history row; history for `enabled`, config, schedule and linkage changes
- [ ] Central audit event on create / activate / pause / run / retry / cancel
- [ ] Human write paths to runs and history removed once the engine writes them
- [ ] Maker-checker approval for activation of rules that write to statutory modules
- [ ] Cross-tenant and authorization tests (see §6)

---

## 5. Frontend

- [x] `#automation` → `AutomationDashboardPage` in `staticRoutes` (`frontend/src/App.tsx`)
- [x] `#automation/builder` → `AutomationBuilderPage` in `staticRoutes`
- [x] `#automation/<id>` → `AutomationRuleDetailsPage` in `patternRoutes`
- [x] Sidebar group `automation` ("Automation", icon `Workflow`) with "Automation Dashboard" and "Automation Builder" (`frontend/src/app/navigation.ts`)
- [x] `frontend/src/api/automation.ts` exports `listAutomationRules`, `getAutomationRule`, `listAutomationRuns`, `listAutomationHistory` and the three types
- [x] Dashboard page is wired (rules table, four count cards, text search)
- [x] Rule details page is wired (details, runs table, history table)
- [x] Builder page renders `PendingScreen` titled "Automation Builder"
- [x] `SettingsOverviewPage.tsx` counts rules via `useTenantQuery(['automation-rules'])`
- [ ] Builder screen built to mock `19.1 automation-builder.png`
- [ ] Dashboard brought to mock `19.2 automation-dashboard.png` (run-based cards, filters, trend chart, actions)
- [ ] Create / edit / enable / pause / test / retry UI and the matching API client functions
- [ ] `useTenantQuery` + `QueryState` for loading / empty / error and tenant-switch refetch
- [ ] Shared `ui` primitives (`Page`, `StatCard`, `SectionCard`, `StatusTag`, `FilterBar`) and `DESIGN.md` layout
- [ ] Formatted dates and resolved entity names instead of raw ISO strings and UUIDs
- [ ] Horizontal scroll on wide tables; responsive gutters
- [ ] Permission-aware controls once `automation.manage` exists
- [ ] Notice that `ACTIVE` rules do not execute until the engine exists
- [ ] `npx tsc --noEmit` run and recorded
- [ ] `npm run build` run and recorded

---

## 6. Tests

- [x] `backend/tests/test_automation_models.py` exists with three model tests
- [x] `backend/tests/test_billing_slice_reports.py::test_automation_runs_listing_is_one_tenant_scoped_bounded_query` exists
- [x] `backend/tests/test_integration_hardening.py` requires `automation.py`; `test_cross_module_reference_conventions.py` inspects `automation_rule.py`
- [x] `frontend/e2e/pr053-critical-navigation.spec.ts` includes `#automation`
- [ ] API tests for all nine routes (`test_automation_api.py`)
- [ ] Tenant-isolation tests (`test_automation_tenant_isolation.py`)
- [ ] Authorization tests (`test_automation_authorization.py`)
- [ ] Validation / vocabulary tests after enforcement
- [ ] Engine tests after the engine exists
- [ ] Frontend unit tests for the three pages; Playwright flow
- [ ] Migration round-trip test
- [ ] `python -m pytest tests/test_automation_models.py -q` run and recorded
- [ ] `python -m pytest tests/test_billing_slice_reports.py -q -k automation` run and recorded
- [ ] `npm run test` run and recorded

---

## 7. Documentation

- [x] `README.md`, `SPEC.md`, `REQUIREMENTS.md`, `ACCEPTANCE.md`, `API.md`, `DATABASE.md`, `FRONTEND.md`, `BACKEND.md`, `SECURITY.md`, `TESTING.md`, `MIGRATION.md`, `CHECKLIST.md` present and complete
- [x] Mock screens `specs/mockscreens/19-automation/19.1 automation-builder.png`, `19.2 automation-dashboard.png` and their prompts referenced
- [x] Audit findings for this module (PR-053, PR-055, PR-056, PR-057, PR-058) summarised in README
- [ ] `docs/architecture/workflow-engine.md`, `docs/architecture/event-driven-design.md`, `docs/api/webhooks.md` aligned with this spec (owned by the docs writers)
- [ ] `CHANGELOG.md` entry for the engine increment when it ships (team-maintained)

---

## 8. Acceptance

- [ ] Verification commands in ACCEPTANCE.md §6 executed and evidence captured
- [ ] Manual smoke in TESTING.md §6 executed
- [ ] Decision recorded whether the register alone is accepted with §4.4 deferred, or acceptance waits for the engine
- [ ] Sign-off table completed

---

## 9. Remediation Backlog (ordered)

1. Enforce vocabularies and status transitions; reject `null` for non-null fields; add pagination to the
   three unbounded routes (clears the PR-057 MEDIUM findings).
2. Validate and version trigger / action configuration; move secrets to PR-046 connections; redact payloads.
3. Record actor and time on every history row; cover all changes; emit central audit events; remove the
   human `POST …/history` path.
4. Introduce `automation.read` / `automation.manage` permission codes (PR-047) and tests for authorization
   and cross-tenant access.
5. Build the scheduler and trigger evaluator for `SCHEDULE` and `DUE_DATE`, with idempotency, then the
   `CREATE_TASK` / `CREATE_REMINDER` / `SEND_NOTIFICATION` adapters; keep `WEBHOOK` behind PR-046 egress controls.
6. Add test-run, run-now, retry, cancel and lifecycle endpoints plus a dashboard summary endpoint.
7. Rebuild the dashboard and build the builder to the mock screens on the shared `ui` primitives, with
   `useTenantQuery`, formatted values and write actions; clear the PR-058 LOW findings.
8. Align model indexes with the migration; plan the `JSONB` / audit-column migration.

---

Static review performed 2026-10-03 against the working tree. No commands were executed; runtime items remain open.
