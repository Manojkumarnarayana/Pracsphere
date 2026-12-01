# PR-045-automation — REQUIREMENTS.md

## 1. Purpose

Testable requirements for **PR-045 — Automation Engine**, with the as-built status of each one against the
working tree on 2026-10-03. Module code `AUT`. Status values: `Built` (verified by reading the source),
`Partial` (exists but incomplete against the statement), `Planned` (nothing in the code yet). No runtime
verification was performed.

---

## 2. Scope

Covers the automation rule register, runs, history, APIs, screens, security, tenancy, tests and
documentation of this batch, and the target engine behaviour the master plan requires (triggers, actions,
scheduled rules, reminders, assignments, escalations, workflow automation). Reminder, task, communication and
integration semantics belong to PR-015, PR-016, PR-037 and PR-046 and are referenced, not restated.

---

## 3. Backend (`REQ-AUT-BE`)

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-AUT-BE-001 | The system must store an automation rule with `rule_code`, `rule_name`, `trigger_type`, `action_type`, optional `entity_id`, `module_code`, trigger and action configuration, schedule metadata, linkage, `status`, `enabled`, last / next run and owner. | Built | `backend/app/models/automation_rule.py` |
| REQ-AUT-BE-002 | `rule_code` must be unique within a tenant and a duplicate must be rejected with 409. | Built | `uq_automation_rule_tenant_code`; `create_rule` catches `IntegrityError` → 409 |
| REQ-AUT-BE-003 | `entity_id` supplied on create must belong to the caller's tenant, otherwise 400. | Built | `create_rule` selects `Entity` by id and `tenant_id`; `Invalid entity` |
| REQ-AUT-BE-004 | Codes (`rule_code`, `module_code`, `trigger_type`, `action_type`, `status`, run `run_source` / `status`, history `event_type` / `from_status` / `to_status`) must be normalised to upper case on write. | Built | `create_rule`, `update_rule`, `create_run`, `create_history` |
| REQ-AUT-BE-005 | `trigger_type` and `action_type` must be restricted to the vocabularies in SPEC.md section 5 and rejected otherwise (422). | Planned | schemas accept any `str` up to 60 chars |
| REQ-AUT-BE-006 | `status` must follow the lifecycle `DRAFT → ACTIVE ↔ PAUSED → DISABLED → ARCHIVED`; invalid transitions must be rejected. | Planned | `update_rule` sets any string |
| REQ-AUT-BE-007 | `trigger_config_json` and `action_config_json` must be valid JSON matching a per-type schema, and the schema version must be stored. | Planned | `Text` columns, no parsing |
| REQ-AUT-BE-008 | A `SCHEDULE` rule must have a parseable `schedule_expression` and a valid IANA `timezone`; `next_run_at` must be computed from them, never typed in. | Planned | both free text; `next_run_at` is a request field |
| REQ-AUT-BE-009 | The system must evaluate triggers (events, status changes, due dates, schedules) for `ACTIVE` and `enabled` rules and create a run for each match. | Planned | no evaluator; `backend/app/workers/*` are one-line placeholders |
| REQ-AUT-BE-010 | The system must execute the rule's action through an adapter per `action_type` and never call MCA, e-mail or webhook endpoints directly from the router. | Planned | no dispatcher, no adapter |
| REQ-AUT-BE-011 | Each execution attempt must be recorded as an `automation_runs` row with source, status, timestamps, payloads, `attempt_number`, `retry_count`, error code / message. | Partial | row shape exists; rows are created only by `POST …/runs` with caller-supplied values |
| REQ-AUT-BE-012 | Creating or completing a run must update the rule's `last_run_at` and, for schedules, `next_run_at`. | Planned | `create_run` does not touch the rule |
| REQ-AUT-BE-013 | Failed runs must be retried per a configurable policy and escalated (notification to `owner_reference`) after the final failure. | Planned | counters only |
| REQ-AUT-BE-014 | Trigger processing must be idempotent per rule and trigger occurrence. | Planned | — |
| REQ-AUT-BE-015 | A manual "run now" and a "test rule" (dry run, no side effects, `run_source = TEST`) must exist. | Planned | no endpoint |
| REQ-AUT-BE-016 | `PATCH` with `null` for a non-nullable field must return 422, not an unhandled 500. | Planned | `update_rule` passes `None` to `setattr` |
| REQ-AUT-BE-017 | `GET /automation/runs` must join runs to rules inside the tenant and return rule name, code and module with each run. | Built | `list_all_runs`, `AutomationRunListItem` |

---

## 4. Database (`REQ-AUT-DB`)

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-AUT-DB-001 | Tables `automation_rules`, `automation_runs`, `automation_history` must be created by an Alembic migration in the linear chain. | Built | `0045_automation.py` (`down_revision = "0044_ai_compliance"`) |
| REQ-AUT-DB-002 | Every table must carry a non-null, indexed `tenant_id` FK to `tenants.id`. | Built | `ix_automation_rules_tenant_id`, `ix_automation_runs_tenant_id`, `ix_automation_history_tenant_id` |
| REQ-AUT-DB-003 | Runs and history must reference `automation_rules.id` with an indexed FK. | Built | `ix_automation_runs_rule_id`, `ix_automation_history_rule_id` |
| REQ-AUT-DB-004 | Status, enabled and run-status columns used by filters must be indexed. | Built | `ix_automation_rules_status`, `ix_automation_rules_enabled`, `ix_automation_runs_status` (migration only) |
| REQ-AUT-DB-005 | Model and migration must agree so that autogenerate is a no-op. | Partial | the three filter indexes in DB-004 are not declared on the models |
| REQ-AUT-DB-006 | Vocabulary columns must be constrained (check constraint or lookup). | Planned | free `String(40/60/80)` |
| REQ-AUT-DB-007 | History must be append-only and survive rule deletion (no cascade, or archive before delete). | Planned | FK `ondelete="CASCADE"` on `rule_id` and `tenant_id` |
| REQ-AUT-DB-008 | Rule and run rows must record the acting user (`created_by`, `updated_by`) and history rows an `actor_user_id`. | Planned | no such columns |
| REQ-AUT-DB-009 | `automation_runs` must have an index supporting "newest runs for a tenant" (`tenant_id`, `created_at desc`). | Planned | single-column indexes only |

---

## 5. API (`REQ-AUT-API`)

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-AUT-API-001 | All routes must be served under `/api/v1/automation` and require `Authorization: Bearer` and `X-Tenant-ID`. | Built | `backend/app/api/router.py`; `get_tenant_context` |
| REQ-AUT-API-002 | `GET /automation/rules` must support filters `q`, `entity_id`, `module_code`, `trigger_type`, `action_type`, `status`, `enabled`. | Built | `list_rules` |
| REQ-AUT-API-003 | `POST /automation/rules` must return 201 with the created rule and write an `AUTOMATION_RULE_CREATED` history row. | Built | `create_rule` |
| REQ-AUT-API-004 | `PATCH /automation/rules/{rule_id}` must apply only the fields sent and write `AUTOMATION_RULE_STATUS_CHANGED` when `status` changes. | Built | `update_rule` (`exclude_unset=True`) |
| REQ-AUT-API-005 | `GET` / `POST /automation/rules/{rule_id}/runs` and `/history` must 404 when the rule is not in the tenant. | Built | `get_rule_or_404` |
| REQ-AUT-API-006 | `GET /automation/runs` must support `status`, `rule_id`, `created_from`, `limit` (1–1000, default 200) and `offset`. | Built | `list_all_runs` |
| REQ-AUT-API-007 | `GET /automation/rules`, `…/runs` and `…/history` per rule must be paginated. | Planned | no `limit` on those three routes |
| REQ-AUT-API-008 | Endpoints must exist to activate, pause, disable, archive, test, run-now, retry and cancel. | Planned | not declared |
| REQ-AUT-API-009 | Error bodies must carry `detail` plus `error{code,message,request_id}`. | Built | `backend/app/core/exceptions.py` (platform-wide) |
| REQ-AUT-API-010 | A dashboard summary endpoint must return counts (active, scheduled, failed), success rate, next scheduled run and recent / failed runs. | Planned | the UI derives counts from the full rule list |

---

## 6. Frontend (`REQ-AUT-FE`)

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-AUT-FE-001 | `#automation` must render the Automation Dashboard listing the tenant's rules. | Built | `App.tsx` `staticRoutes`; `AutomationDashboardPage.tsx` |
| REQ-AUT-FE-002 | `#automation/<uuid>` must render the rule's details, runs and history. | Built | `patternRoutes`; `AutomationRuleDetailsPage.tsx` |
| REQ-AUT-FE-003 | `#automation/builder` must render the Automation Builder (mock `19.1`). | Planned | `AutomationBuilderPage.tsx` is a `PendingScreen` |
| REQ-AUT-FE-004 | The sidebar must expose "Automation Dashboard" and "Automation Builder". | Built | `navigation.ts` group `automation` |
| REQ-AUT-FE-005 | The dashboard must offer filters for automation type, module, status and last run, and the actions Create Automation, Create Workflow Rule, View Runs, Retry Failed Run. | Planned | text search only; no actions |
| REQ-AUT-FE-006 | The dashboard must show Active Automations, Scheduled Jobs, Failed Runs, Success Rate cards and an execution-trend chart. | Partial | cards Rules / Active / Enabled / Paused computed client-side; no runs, no chart |
| REQ-AUT-FE-007 | Screens must show loading, empty and error states using `QueryState` / `useTenantQuery`. | Partial | details page shows a text "Loading…"; dashboard has none; no error state |
| REQ-AUT-FE-008 | Screens must use `DESIGN.md` primitives (`Page`, `StatCard`, `SectionCard`, `StatusTag`, `FilterBar`) and be responsive. | Planned | raw antd with `maxWidth: 1450` |
| REQ-AUT-FE-009 | Users must be able to create, edit, enable / pause, test and retry rules from the UI, subject to permission. | Planned | `frontend/src/api/automation.ts` has no write function |
| REQ-AUT-FE-010 | Timestamps and identifiers must be formatted (`utils/format.ts`), never raw ISO strings or UUIDs. | Planned | raw values rendered |

---

## 7. Security (`REQ-AUT-SEC`)

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-AUT-SEC-001 | Mutations must require an administrative role or permission. | Partial | `require_admin` (`owner`, `admin`, `superuser`) |
| REQ-AUT-SEC-002 | Permission codes `automation.read` and `automation.manage` must gate reads and mutations and be seeded. | Planned | no automation code in `backend/scripts/seed_permissions.py` or `app/core/rbac.py` |
| REQ-AUT-SEC-003 | Secrets in action configuration (webhook tokens, credentials) must be stored in the integration connection (PR-046), never in `action_config_json`. | Planned | free text accepted |
| REQ-AUT-SEC-004 | Webhook targets must be validated against an allow-list and private-network ranges blocked. | Planned | no webhook execution |
| REQ-AUT-SEC-005 | Payload and error columns must be redacted of tokens and PII before storage and size-capped. | Planned | — |

---

## 8. Audit (`REQ-AUT-AUD`)

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-AUT-AUD-001 | Rule creation, status change and run creation must leave a history record. | Built | three `AutomationHistory` inserts in the router |
| REQ-AUT-AUD-002 | Every rule change (including `enabled`, configuration, schedule, linkage) must leave a history record with actor and time. | Planned | only `status` is tracked; no actor / `event_at` on system rows |
| REQ-AUT-AUD-003 | Activation, pause, manual run, retry and cancel must emit a central audit event. | Planned | `backend/app/audit/*` placeholders |

---

## 9. Tenancy (`REQ-AUT-TEN`)

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-AUT-TEN-001 | Every read and write must be filtered by `context.tenant.id`. | Built | all nine handlers |
| REQ-AUT-TEN-002 | Child rows (runs, history) must carry and filter their own `tenant_id`, not only the parent's. | Built | `tenant_id` on all three tables; `list_runs`, `list_history`, `list_all_runs` filter it |
| REQ-AUT-TEN-003 | `linked_reference_id` must be validated against the tenant for known `linked_reference_type` values. | Planned | free text |

---

## 10. Tests (`REQ-AUT-TEST`)

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-AUT-TEST-001 | Model construction tests for the three models. | Built | `backend/tests/test_automation_models.py` (3 tests) |
| REQ-AUT-TEST-002 | `list_all_runs` must be covered for tenant scoping, bounding and rule-name projection. | Built | `test_billing_slice_reports.py::test_automation_runs_listing_is_one_tenant_scoped_bounded_query` |
| REQ-AUT-TEST-003 | API tests for all nine routes (201 / 200 / 404 / 409 / 400 / 403). | Planned | — |
| REQ-AUT-TEST-004 | Cross-tenant tests (rule of tenant A invisible and immutable from tenant B). | Planned | — |
| REQ-AUT-TEST-005 | Engine tests (trigger match, dispatch, retry, idempotency) once built. | Planned | — |
| REQ-AUT-TEST-006 | Frontend unit test for the dashboard and details pages; Playwright flow create → activate → run. | Planned | only `pr053-critical-navigation.spec.ts` loads `#automation` |

---

## 11. Documentation (`REQ-AUT-DOC`)

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| REQ-AUT-DOC-001 | The spec folder must hold the twelve standard documents. | Built | this folder |
| REQ-AUT-DOC-002 | `docs/architecture/workflow-engine.md` and `docs/api/webhooks.md` must describe the target engine and webhook contract consistently with this spec. | Partial | files exist; content owned by the docs writers |

---

## 12. Traceability Summary

| Group | Built | Partial | Planned |
| --- | --- | --- | --- |
| BE | 5 | 1 | 11 |
| DB | 4 | 1 | 4 |
| API | 7 | 0 | 3 |
| FE | 3 | 2 | 5 |
| SEC | 0 | 1 | 4 |
| AUD | 1 | 0 | 2 |
| TEN | 2 | 0 | 1 |
| TEST | 2 | 0 | 4 |
| DOC | 1 | 1 | 0 |
