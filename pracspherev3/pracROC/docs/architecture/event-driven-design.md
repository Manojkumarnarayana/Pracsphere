# Event-driven design

This document states what PracROC's asynchronous architecture is meant to be — domain events, a transactional outbox, workers and schedulers on Redis and Celery — and what exists today, which is none of it. Every module currently works through synchronous CRUD routers that write their own `*_history` rows inside the request transaction. It is for engineers who are about to build the first worker or the first event consumer, and for anyone reading a status such as `QUEUED`, `PENDING` or `RUNNING` in the database and assuming a process is behind it.

## Where things stand

```text
                 TARGET                                  TODAY
 request ─► service ─► commit ─┬─► outbox row        request ─► router ─► commit
                               └─► response                       │
 outbox relay ─► Redis broker ─► Celery workers                   └─► *_history row
                 ├─ compliance_tasks  (evaluate rules)                 (same transaction)
                 ├─ reminder_tasks    (send reminders)
                 ├─ mca_tasks         (sync MCA)                   no broker use
                 ├─ document_tasks    (merge / PDF)                no worker process
                 └─ report_tasks      (MIS exports)                no scheduler
 beat scheduler ─► periodic jobs → observability_job_runs          Redis: TCP health probe only
```

## Current implementation

### Nothing event-driven is built

| Component | Path | State |
| --- | --- | --- |
| Celery app and task modules | `backend/app/workers/celery_app.py`, `compliance_tasks.py`, `reminder_tasks.py`, `mca_tasks.py`, `document_tasks.py`, `report_tasks.py` | 2-line placeholders (a comment such as `# worker celery_app`); nothing defines a Celery application or a task |
| Redis client | `backend/app/core/redis.py` | 2-line placeholder (`# redis`) |
| Redis configuration | `backend/app/core/config.py: redis_url = "redis://localhost:6390/0"` | Read only by `probe_redis()` in `backend/app/api/v1/health.py`, which checks TCP reachability; `probe_redis()` is called by the system-health view `GET /api/v1/settings/system-health` in `backend/app/api/v1/settings.py` |
| Dependencies | `backend/requirements.txt`: `redis`, `celery` | Installed, not imported anywhere under `backend/app/` |
| Audit event bus | `backend/app/audit/{service,events,middleware}.py` | 2-line placeholders; no central audit service |
| Infrastructure | `redis` service in `docker-compose.yml`, `docker-compose.dev.yml`, `docker-compose.prod.yml` (dev port 6390 on `127.0.0.1`) | Container defined; no worker or beat container; `infrastructure/redis/` is empty |
| Outbox table | — | Does not exist in any migration (`backend/migrations/versions/0002…0053`) |
| Domain event types | — | No `events.py`, no event names, no publish/subscribe code |

The rate limiter in `backend/app/core/rate_limit.py` is also in-process; its docstring says to move the counters to Redis before scaling out. The only cross-request correlation that exists is `X-Request-ID`, set by `RequestContextMiddleware` in `backend/app/core/middleware.py` and echoed in error bodies.

### What substitutes for events today

Every module records change inside the HTTP request, in the same SQLAlchemy session, and commits once:

1. **History rows written by routers.** There are 36 `*_history` model files under `backend/app/models/` (for example `compliance_item_history`, `filing_status_history`, `mca_sync_history`, `integration_history`, `automation_history`, `security_history`). Routers add a row when a tracked field changes, for example `backend/app/api/v1/compliance.py:update_item` writes `event_type="STATUS_CHANGED"` or `"OWNER_CHANGED"` with `changed_by_id` from the session. The row names are event-like, but they are consumed by nothing.
2. **Status columns as queue state.** `compliance_reminder_history.reminder_status` defaults to `"QUEUED"`, `mca_sync_jobs.status`, `integration_runs.status`, `automation_runs.status` and `observability_job_runs.status` default to `"PENDING"`. These values are set and advanced by API callers through `POST`/`PATCH`; no process picks them up.
3. **In-app notifications by direct call.** `backend/app/services/notifications.py:create_notification(db, tenant_id=..., user_id=..., title=..., severity=...)` adds a `notifications` row (table from `0052_shell_notifications.py`; severities `CRITICAL`, `WARNING`, `INFO`; recipient must be an active member; a linked entity must belong to the tenant). The service docstring says modules call it "from the code path where the event actually happens"; as of this review only `backend/tests/test_shell_notifications.py` calls it. The inbox API is `backend/app/api/v1/notifications.py` (`GET /api/v1/notifications`, `/summary`, `/unread-count`, `POST /read-all`, `/read`, `/{id}/read`, `/{id}/unread`).
4. **Security events by API.** `POST /api/v1/security/audit-events` (`backend/app/api/v1/security.py`) stores `security_audit_events` rows including `previous_event_hash` and `event_hash` taken from the request body; the hash chain is not computed server-side.

### The data side of automation (PR-045)

| Table | Purpose | Key columns (defaults) |
| --- | --- | --- |
| `automation_rules` | A trigger → action rule | `rule_code` (unique per tenant: `uq_automation_rule_tenant_code`), `rule_name`, `module_code`, `trigger_type`, `action_type`, `trigger_config_json`, `action_config_json`, `schedule_expression`, `timezone`, `linked_reference_type/id`, `status` (`"DRAFT"`), `enabled` (`false`), `last_run_at`, `next_run_at`, `owner_reference` |
| `automation_runs` | One execution of a rule | `rule_id` (FK CASCADE), `run_source` (`"SYSTEM"`), `status` (`"PENDING"`), `triggered_at`, `started_at`, `completed_at`, `input_payload_json`, `output_payload_json`, `attempt_number` (`1`), `retry_count` (`0`), `error_code`, `error_message`, `external_reference` |
| `automation_history` | Rule lifecycle events | `rule_id`, `event_type` (`AUTOMATION_RULE_CREATED`, `AUTOMATION_RULE_STATUS_CHANGED`, `AUTOMATION_RUN_CREATED` written by the router), `from_status`, `to_status`, `event_at`, `related_reference_type/id` |

Router: `backend/app/api/v1/automation.py` — `GET/POST /api/v1/automation/rules`, `GET/PATCH /automation/rules/{rule_id}`, `GET/POST /automation/rules/{rule_id}/runs`, `GET /automation/runs`, `GET/POST /automation/rules/{rule_id}/history`. Writes require the local `require_admin` (`owner`, `admin`, `superuser`). `schedule_expression` and `next_run_at` are stored and never read by a scheduler; a run is a row created by `POST`, not an execution. Frontend: `frontend/src/api/automation.ts`; `AutomationDashboardPage.tsx` and `AutomationRuleDetailsPage.tsx` are wired, `AutomationBuilderPage.tsx` (`#automation/builder`) is `PendingScreen`.

### The data side of job observability (PR-049)

`observability_job_runs` (`backend/app/models/observability_job_run.py`): `job_code`, `job_name`, `queue_name`, `status` (`"PENDING"`), `scheduled_at`, `started_at`, `completed_at`, `attempt_number`, `retry_count`, `payload_reference`, `result_reference`, `error_code`, `error_message`, `duration_ms`, `worker_reference`. Router `backend/app/api/v1/observability.py`: `GET /api/v1/observability/jobs` (filters `q`, `status`) and `POST /api/v1/observability/jobs` guarded by `require_observability_admin`. This is the table a future worker should write its heartbeat and outcome into; today rows are entered by API callers. Frontend: `frontend/src/api/observability.ts` exports `listObservabilityJobs`, but no page calls it; `ObservabilityDashboardPage.tsx` is wired to services and alerts (`listObservabilityServices`, `listObservabilityAlerts`), not to job runs.

## Target design (not built)

### Domain events

Each module publishes a small set of named events after its transaction commits. Proposed names follow the data already in the history tables:

```text
compliance.item.status_changed      compliance.item.generated
filing.status_changed               filing.srn_recorded
document.version_added              document.request_fulfilled
task.assigned  task.review_decided  task.approval_decided
mca.sync_job.completed              integration.run.completed
entity.financial_year.opened        dsc.certificate.expiring
```

Event envelope (proposal): `event_id`, `event_type`, `tenant_id`, `occurred_at`, `actor_user_id`, `aggregate_type`, `aggregate_id`, `payload_json`, `request_id` (from `X-Request-ID`).

### Transactional outbox

```text
 router / service                outbox relay (worker)           consumers
 ───────────────                 ──────────────────────          ─────────
 write aggregate                 SELECT ... FOR UPDATE SKIP      Celery tasks keyed
 + *_history row                 LOCKED unpublished rows         by event_type
 + outbox row  ── commit ──►     publish to Redis stream/queue   (idempotent on
                                 mark published_at               event_id)
```

| Item | Status | Notes |
| --- | --- | --- |
| `outbox_events` table (`tenant_id`, `event_type`, `aggregate_*`, `payload_json`, `published_at`, `attempts`) | Planned | New migration after `0053_mockscreen_merge` |
| Publisher helper used by routers after `db.commit()` | Planned | Keep the write in the same transaction as the aggregate; never publish before commit |
| Relay worker with at-least-once delivery | Planned | Consumers must be idempotent; dedupe on `event_id` |
| Celery application in `workers/celery_app.py` using `settings.redis_url` as broker and result backend | Planned | Separate `worker` and `beat` services in the compose files |
| Task modules: `compliance_tasks` (rule evaluation, see `compliance-engine.md`), `reminder_tasks` (turn `compliance_reminder_rules` into `compliance_reminder_history` rows and send through the email/SMS adapters), `mca_tasks` (`integration-layer.md`), `document_tasks` (merge/PDF, `document-engine.md`), `report_tasks` (PR-039 `report_runs` / `report_exports`) | Planned | All placeholders today |
| Scheduler (Celery beat) driving `automation_rules.schedule_expression` and writing `observability_job_runs` | Planned | Rows exist, scheduler does not |
| Automation executor: `trigger_type` subscribed to domain events; `action_type` mapped to actions (create task, send reminder, escalate, call webhook) with `automation_runs` as the execution log | Planned | Executor absent |
| Central audit service (`app/audit/service.py`) consuming events to write one audit stream, with server-computed hash chain for `security_audit_events` | Planned | Hash values currently client-supplied |
| Notification fan-out: event consumers call `create_notification` | Planned | Service exists; no production caller |
| Redis-backed rate limiting and shared counters | Planned | `core/rate_limit.py` docstring |
| Dead-letter handling and retry policy (`attempt_number`, `retry_count` columns already exist on runs) | Planned | |

### Design constraints to keep

- Tenant isolation: every event and every task argument carries `tenant_id`, and consumers re-resolve the tenant before touching rows (platform rule 3).
- Audit: an event consumer that changes compliance-relevant state writes the module's history row exactly as the router does today (platform rule 4).
- Human review: no worker may promote AI output or MCA snapshot values into statutory fields; it may only create review items (platform rule 5).
- Evidence: workers add document versions; they never overwrite objects (platform rule 6).
- Migrations: the outbox and any new column arrive through Alembic (platform rule 7).

## Related

- Specs: [`../../specs/PR-045-automation/README.md`](../../specs/PR-045-automation/README.md), [`../../specs/PR-049-observability/README.md`](../../specs/PR-049-observability/README.md), [`../../specs/PR-048-audit-security/README.md`](../../specs/PR-048-audit-security/README.md), [`../../specs/PR-015-compliance-calendar-reminders/README.md`](../../specs/PR-015-compliance-calendar-reminders/README.md), [`../../specs/PR-037-communications/README.md`](../../specs/PR-037-communications/README.md)
- Operations: [`../operations/observability.md`](../operations/observability.md), [`../operations/monitoring.md`](../operations/monitoring.md), [`../security/audit-logging.md`](../security/audit-logging.md)
- Sibling docs: [`backend-architecture.md`](backend-architecture.md), [`compliance-engine.md`](compliance-engine.md), [`workflow-engine.md`](workflow-engine.md), [`integration-layer.md`](integration-layer.md), [`document-engine.md`](document-engine.md)

_Last reviewed: 2026-10-03 (static review of the working tree)._
