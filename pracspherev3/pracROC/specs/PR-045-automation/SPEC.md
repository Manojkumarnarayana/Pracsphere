# PR-045-automation — SPEC.md

## 1. Specification

| Field | Value |
| --- | --- |
| ID | `PR-045-automation` |
| Name | Automation Engine |
| Product | PracROC |
| Status | Partial — register and read-only UI built; engine not built |
| Priority | Medium (enterprise extra; after the first usable milestone) |
| Type | Feature batch (backend + migration + frontend + tests) |
| Dependencies | PR-001, PR-002, PR-003, PR-006; migration parent `0044_ai_compliance` |

---

## 2. Purpose

PracROC Automation manages rules that react to events or schedules. A rule couples one trigger
(something that happens, or a point in time) with one action (something PracROC should do), scoped to a
tenant and optionally to one entity, one module and one referenced record. The engine evaluates triggers,
executes actions, records every attempt as a run, and keeps a history of what happened to each rule, so
that reminders, task creation, assignments, escalations and outbound notifications stop depending on
manual follow-up.

The as-built batch delivers the register for those rules and runs. It stores the rule, its configuration,
its runs and its history, and exposes them through tenant-scoped APIs and two read-only screens. It does
not evaluate, schedule, execute or retry anything. The previous SPEC closed with: "This batch does not
silently execute unconfigured external actions." That remains true and is stronger than intended — the
batch executes no action at all.

---

## 3. Objectives

1. Hold one tenant-unique, versionable definition per automation rule with trigger, action, schedule and
   scope. — **Built** (definition), **Planned** (versioning).
2. Record every execution attempt with payloads, timing, attempt / retry counters and error detail. —
   **Built** as a record posted through the API; **Planned** as system-generated.
3. Keep a lifecycle and activity history per rule. — **Partial** (three event types written automatically).
4. Evaluate triggers from module events, status changes, due dates and schedules. — **Planned**.
5. Execute actions against PR-015 reminders, PR-016 tasks, notifications, PR-037 communications and
   PR-046 webhooks, each behind an adapter, never directly. — **Planned**.
6. Let an administrator build, test, activate, pause and retry rules from the Automation Builder and
   Dashboard. — **Planned** (read-only screens only).
7. Enforce tenant isolation and administrative authorization on every mutation. — **Built** (role set),
   **Planned** (permission codes).

---

## 4. Scope

In scope (this batch):

- `automation_rules`, `automation_runs`, `automation_history` and migration `0045_automation`.
- Nine REST routes under `/api/v1/automation`.
- `AutomationDashboardPage`, `AutomationRuleDetailsPage`, reserved `#automation/builder` route.
- Vocabularies for trigger type, action type, rule status, run source, run status and history event type
  (section 5) — as documentation, to be enforced in a later increment.
- Target engine design (section 6) so that the data model is not changed when the engine arrives.

Out of scope: see [README.md](README.md) "Out of Scope" (reminder rules, work tasks, communications,
report schedules, integration adapters, RBAC, audit, observability, statutory due-date rules).

---

## 5. Domain Model and Business Rules

### 5.1 Concepts

| Concept | Table / class | Meaning |
| --- | --- | --- |
| Automation rule | `automation_rules` / `AutomationRule` | A named, tenant-unique (`tenant_id`, `rule_code`) pairing of one trigger and one action, with optional entity, module and reference scope, schedule metadata, status and `enabled` flag. |
| Run | `automation_runs` / `AutomationRun` | One attempt to execute a rule: source, status, triggered / started / completed times, input and output payloads, `attempt_number`, `retry_count`, error code and message, external reference. |
| History event | `automation_history` / `AutomationHistory` | An append-style record of something that happened to a rule: event type, from / to status, time, related reference. |

### 5.2 Trigger types (target vocabulary; stored as free text today)

`EVENT`, `SCHEDULE`, `STATUS_CHANGE`, `DUE_DATE`, `DOCUMENT`, `FILING`, `COMPLIANCE`, `MANUAL`, `OTHER`.

Intended meaning: `EVENT` — a named domain event (see `docs/architecture/event-driven-design.md`);
`SCHEDULE` — `schedule_expression` in `timezone`; `STATUS_CHANGE` — a module record's status moved into a
configured value; `DUE_DATE` — a compliance due date is N days away or overdue; `DOCUMENT` / `FILING` /
`COMPLIANCE` — module-specific events (document uploaded or expiring, filing status or SRN change, checklist
item overdue); `MANUAL` — run only when a user asks. The per-type parameters live in `trigger_config_json`.

### 5.3 Action types (target vocabulary; stored as free text today)

`CREATE_TASK`, `SEND_NOTIFICATION`, `CREATE_REMINDER`, `UPDATE_STATUS`, `CREATE_COMMUNICATION`,
`CREATE_DOCUMENT`, `RUN_REPORT`, `WEBHOOK`, `OTHER`.

Intended target of each: `CREATE_TASK` → `work_tasks` (PR-016); `CREATE_REMINDER` →
`compliance_reminder_rules` / reminder history (PR-015); `SEND_NOTIFICATION` → `notifications`;
`CREATE_COMMUNICATION` → `communication_messages` (PR-037); `RUN_REPORT` → report run (PR-039);
`WEBHOOK` → outbound call through an integration adapter (PR-046); `UPDATE_STATUS` → a module record named by
`linked_reference_type` / `linked_reference_id`, subject to that module's own rules and maker-checker.
The per-type parameters live in `action_config_json`.

### 5.4 Rule statuses

`DRAFT`, `ACTIVE`, `PAUSED`, `DISABLED`, `ARCHIVED`. Default `DRAFT` (model default and migration
`server_default`). Target transitions: `DRAFT → ACTIVE`, `ACTIVE ↔ PAUSED`, `ACTIVE | PAUSED → DISABLED`,
any → `ARCHIVED`; only `ACTIVE` rules with `enabled = true` are evaluated. As built, `status` is any string
(upper-cased) and `enabled` is an independent boolean with no effect.

### 5.5 Run sources and statuses

`run_source` default `SYSTEM`; other intended values `SCHEDULE`, `EVENT`, `MANUAL`, `RETRY`, `TEST`.
Run `status` default `PENDING`; vocabulary `PENDING`, `RUNNING`, `SUCCEEDED`, `PARTIAL`, `FAILED`,
`CANCELLED`. `attempt_number ≥ 1`, `retry_count ≥ 0` (enforced by the Pydantic schema only).

### 5.6 History event types written by the router

| `event_type` | When | Fields set |
| --- | --- | --- |
| `AUTOMATION_RULE_CREATED` | `create_rule` | `to_status` |
| `AUTOMATION_RULE_STATUS_CHANGED` | `update_rule`, when `status` differs after the patch | `from_status`, `to_status` |
| `AUTOMATION_RUN_CREATED` | `create_run` | `related_reference_type = "RUN"`, `related_reference_id = <run id>` |

Any other `event_type` can be inserted by an admin through `POST …/history` (upper-cased).

### 5.7 Business rules actually enforced

- `rule_code` is unique per tenant (`uq_automation_rule_tenant_code`); a duplicate returns 409.
- `entity_id`, when supplied on create, must belong to the caller's tenant (400 `Invalid entity`).
- `rule_code`, `module_code`, `trigger_type`, `action_type`, `status`, `run_source`, run `status`,
  `event_type`, `from_status`, `to_status` are upper-cased on write.
- Mutations require membership role `owner`, `admin` or `superuser`.
- Everything else (JSON validity, vocabulary, transitions, schedule syntax, timezone validity,
  `enabled`/`status` consistency, run timestamps ordering) is unenforced.

---

## 6. Architecture and Flow

As built:

```text
Browser (#automation, #automation/<id>)
   │  listAutomationRules / getAutomationRule / listAutomationRuns / listAutomationHistory
   ▼
FastAPI router backend/app/api/v1/automation.py  (Bearer JWT + X-Tenant-ID → TenantContext)
   │  select / insert on AutomationRule, AutomationRun, AutomationHistory (tenant_id filtered)
   ▼
PostgreSQL: automation_rules ─1:n─ automation_runs
                             └─1:n─ automation_history
```

Target (not yet implemented):

```text
Module event bus (docs/architecture/event-driven-design.md) ──┐
Due-date scanner (compliance calendar, PR-015) ───────────────┤
Scheduler (schedule_expression + timezone → next_run_at) ─────┼──► Trigger evaluator
Manual "Run now" / "Test rule" API ───────────────────────────┘        │ matches ACTIVE + enabled rules,
                                                                      │ evaluates trigger_config_json
                                                                      ▼
                                                            automation_runs (PENDING → RUNNING)
                                                                      │
                                                                      ▼
                                             Action dispatcher ── adapter per action_type ──► work_tasks,
                                             (idempotency key per rule + trigger occurrence)   reminders,
                                                                      │                        notifications,
                                                                      ▼                        communications,
                                             run SUCCEEDED / PARTIAL / FAILED (+ retry policy,  webhooks (PR-046)
                                             escalation after N failures), rule.last_run_at /
                                             next_run_at updated, history + central audit event
```

Workers would live in `backend/app/workers/` (today one-line placeholders; `celery` and `redis` are listed
in `backend/requirements.txt` but nothing configures them).

---

## 7. Data Model Summary

| Table | Key columns | Notes |
| --- | --- | --- |
| `automation_rules` | `id`, `tenant_id` (FK `tenants` CASCADE), `entity_id` (FK `entities` SET NULL), `rule_code`, `rule_name`, `module_code`, `trigger_type`, `action_type`, `trigger_config_json`, `action_config_json`, `schedule_expression`, `timezone`, `linked_reference_type`, `linked_reference_id`, `status`, `enabled`, `last_run_at`, `next_run_at`, `owner_reference`, `notes` | unique (`tenant_id`, `rule_code`); indexes on `tenant_id`, `entity_id`, `status`, `enabled` |
| `automation_runs` | `id`, `tenant_id`, `rule_id` (FK `automation_rules` CASCADE), `run_source`, `status`, `triggered_at`, `started_at`, `completed_at`, `input_payload_json`, `output_payload_json`, `attempt_number`, `retry_count`, `error_code`, `error_message`, `external_reference`, `notes` | indexes on `tenant_id`, `rule_id`, `status` |
| `automation_history` | `id`, `tenant_id`, `rule_id` (FK CASCADE), `event_type`, `from_status`, `to_status`, `event_at`, `related_reference_type`, `related_reference_id`, `notes` | indexes on `tenant_id`, `rule_id`; no actor column |

Full column tables: [DATABASE.md](DATABASE.md).

---

## 8. API Summary

| Method | Path | Handler | Auth |
| --- | --- | --- | --- |
| GET | `/api/v1/automation/rules` | `list_rules` | member |
| POST | `/api/v1/automation/rules` | `create_rule` | admin |
| GET | `/api/v1/automation/rules/{rule_id}` | `get_rule` | member |
| PATCH | `/api/v1/automation/rules/{rule_id}` | `update_rule` | admin |
| GET | `/api/v1/automation/rules/{rule_id}/runs` | `list_runs` | member |
| POST | `/api/v1/automation/rules/{rule_id}/runs` | `create_run` | admin |
| GET | `/api/v1/automation/runs` | `list_all_runs` | member |
| GET | `/api/v1/automation/rules/{rule_id}/history` | `list_history` | member |
| POST | `/api/v1/automation/rules/{rule_id}/history` | `create_history` | admin |

Detail: [API.md](API.md).

---

## 9. Frontend Summary

| Hash | Component | State |
| --- | --- | --- |
| `#automation` | `AutomationDashboardPage` | wired, read-only (four counts + searchable table) |
| `#automation/builder` | `AutomationBuilderPage` | `PendingScreen` |
| `#automation/<uuid>` | `AutomationRuleDetailsPage` | wired, read-only (details, runs, history) |

Sidebar group `Automation` with children "Automation Dashboard" and "Automation Builder". Detail:
[FRONTEND.md](FRONTEND.md).

---

## 10. Platform-Rule Compliance

| Rule | How this batch meets it | Where it does not yet |
| --- | --- | --- |
| 1 Form logic not in UI | Not applicable; no MCA form logic here. | — |
| 2 Configurable, versioned rules; no hard-coded due dates | A `DUE_DATE` trigger must read due dates from the compliance engine (PR-014) and never carry its own statutory date. The data model stores no statutory dates (only run timestamps and `last_run_at` / `next_run_at`). | Rules are not versioned (edits overwrite in place); `trigger_config_json` is unvalidated and could carry a hard-coded date. |
| 3 Tenant isolation | Every query filters `tenant_id = context.tenant.id`; `entity_id` is validated against the tenant; `list_all_runs` filters both tables' `tenant_id`. | `linked_reference_id` is a free string, never validated against the tenant. |
| 4 Audit sensitive mutations | Three history event types are written automatically. | No actor, no `event_at` on system rows; `enabled`, config, schedule and linkage changes are unrecorded; no central audit log (`backend/app/audit/*` placeholders). |
| 5 Human review of AI data | Not applicable; no AI output enters this module. | An `UPDATE_STATUS` action must respect the target module's review rules when built. |
| 6 Never overwrite filing evidence | No evidence stored here. | Runs are mutable only by cascade; `output_payload_json` should become immutable once an engine writes it. |
| 7 Schema change by migration | `0045_automation` creates the three tables. | — |
| 8 Integration adapters, no portal coupling | Nothing calls outward. | `WEBHOOK` / `SEND_NOTIFICATION` must go through PR-046 adapters when built. |
| 9 Preserve versions and provenance | `external_reference` and `run_source` give run provenance. | No rule version, no "created by" on rule or run. |
| 10 Maker-checker for critical workflows | — | Activation of a rule that writes to statutory modules has no approval step. |
| 11 Acceptance checklist | [ACCEPTANCE.md](ACCEPTANCE.md) exists and is not accepted. | — |

---

## 11. Non-Functional Requirements

- Every list query is tenant-filtered and a `tenant_id` index exists on each table; `list_all_runs` is bounded
  (`limit` ≤ 1000). Target: bound `list_rules`, `list_runs`, `list_history` too (`docs/api/pagination.md`).
- Payload columns are `Text`; target cap of 64 KB per payload and redaction of secrets before storage.
- Trigger evaluation must be idempotent per (rule, trigger occurrence) so that a replayed event does not
  create duplicate tasks or messages.
- Scheduled evaluation granularity target: one minute; schedule expressions interpreted in the rule's
  `timezone` (IANA name), default the tenant's timezone.
- Retry policy target: exponential back-off, maximum attempts configurable per rule; escalation after the
  final failure creates a notification to `owner_reference`.
- No runtime behaviour was verified in this review.

---

## 12. Risks and Open Questions

1. A rule that looks configured (`ACTIVE`, `enabled = true`, `next_run_at` set) does nothing. Users may rely
   on reminders that never fire. The UI must say so until the engine exists.
2. `trigger_config_json` / `action_config_json` are free text: a `WEBHOOK` configuration could contain a
   secret or an internal URL. Storage format, validation and secret handling are undecided.
3. Which event bus the trigger evaluator subscribes to is undecided; today no module emits events.
4. Should `CREATE_REMINDER` create a `compliance_reminder_rules` row (a rule) or a reminder occurrence?
   PR-015 owns reminder semantics.
5. Rule versioning: edit in place (current) versus new version on every change to trigger / action.
6. Whether `UPDATE_STATUS` may ever target filing or register records, given maker-checker requirements.
7. Overlap with `report_schedules` (PR-039), which carries its own schedule columns.

---

## 13. Definition of Done

- [x] Three tables, migration, schemas, nine routes, model registration (static review).
- [x] Dashboard and details screens wired to the read endpoints.
- [ ] Vocabularies enforced for trigger, action, status, run source, run status, event type.
- [ ] JSON configuration validated per trigger / action type and versioned.
- [ ] Trigger evaluator, scheduler and action dispatcher with adapters, idempotency and retry.
- [ ] Rule activation, pause, test-run, run-now, retry and cancel endpoints.
- [ ] History with actor and time on every change; central audit event.
- [ ] Permission codes for automation read / manage; cross-tenant and authorization tests.
- [ ] Builder and dashboard brought to the mock screens; write UI.
- [ ] Acceptance criteria in [ACCEPTANCE.md](ACCEPTANCE.md) verified and signed off.
