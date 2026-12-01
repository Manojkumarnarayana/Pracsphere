# PR-065-integration-platform — BACKEND.md

## 1. Files

### 1.1 Added

| File | Contents |
| --- | --- |
| `app/models/integration_outbox_event.py` | `IntegrationOutboxEvent`, outbox status constants |
| `app/models/integration_service_client.py` | `IntegrationServiceClient` |
| `app/services/integration_events/__init__.py` | exports `emit_record_changed`, `classify_change`, `EVENT_TYPES`, `RECORD_TYPES` |
| `app/services/integration_events/records.py` | `RecordSpec` per record type (status, due date, assignee, title, deep-link hash), `rfc3339`, `as_utc` |
| `app/services/integration_events/status.py` | `normalize_status` and the native status lists |
| `app/services/integration_events/envelope.py` | `build_data`, `build_cloud_event`, `DATA_FIELDS` |
| `app/services/integration_events/emit.py` | `emit_record_changed`, `classify_change`, `current_correlation_id` |
| `app/services/integration_events/views.py` | `build_views` (batch entity-name and email lookups), `deep_link` |
| `app/services/integration_events/relay.py` | `relay_pending`, `make_redis_client`, `backoff_minutes`, `MAX_ATTEMPTS` |
| `app/services/integration_auth.py` | client creation, constant-time authentication, scope grant, token response |
| `app/core/service_auth.py` | `ServiceContext`, `get_service_context`, `require_scope` |
| `app/schemas/integration.py` | token, record view, changes page and service-client schemas |
| `app/api/v1/integration_api.py` | machine router (`/integration`) |
| `app/api/v1/integration_clients.py` | tenant-admin router (`/integration-clients`) |
| `app/workers/integration_relay.py` | `run_once`, `run_forever` |
| `scripts/run_integration_relay.py` | relay CLI (`--once`, `--interval`, `--batch`, `--redis-url`) |
| `migrations/versions/0067_integration_platform.py` | see [MIGRATION.md](MIGRATION.md) |

### 1.2 Changed

| File | Change |
| --- | --- |
| `app/core/middleware.py` | `CORRELATION_ID_HEADER`, `resolve_correlation_id`; the middleware sets `correlation_id_var` and echoes the header |
| `app/core/logging.py` | `correlation_id_var`, `get_correlation_id`; JSON logs add `correlation_id` when it differs from `request_id` |
| `app/main.py` | CORS allows and exposes `X-Correlation-ID` |
| `app/core/config.py` | integration settings (below) and their validation |
| `app/core/security.py` | `create_service_token`, `decode_service_token` |
| `app/api/router.py` | registers both routers |
| `app/models/__init__.py` | registers both models |
| `app/models/compliance_item.py`, `work_task.py`, `filing_record.py` | `(tenant_id, updated_at)` index |
| `app/api/v1/compliance.py`, `work.py`, `filings.py`, `filing_references.py`, `event_filing_work_orders.py`, `incorporations.py` | `emit_record_changed` calls (see [SPEC.md](SPEC.md) §3.2) |

---

## 2. Settings

| Setting (env) | Default | Validation |
| --- | --- | --- |
| `INTEGRATION_EVENTS_ENABLED` | `true` | when false, nothing is written to the outbox |
| `INTEGRATION_EVENTS_STREAM` | `pracsphere:events:v1` | not empty |
| `INTEGRATION_EVENTS_REDIS_URL` | unset → `REDIS_URL` | |
| `INTEGRATION_EVENTS_STREAM_MAXLEN` | `100000` | at least 1000 |
| `INTEGRATION_TOKEN_TTL_SECONDS` | `900` | 60–3600 |
| `FRONTEND_BASE_URL` (existing) | `http://localhost:5190` | used for `deep_link` |

No new secret: service tokens are signed with the existing `JWT_SECRET`, whose production checks already apply.

---

## 3. Behaviour

- `emit_record_changed` builds the payload in one place from the record's `RecordSpec`; callers pass only the
  record, the tenant and, for edits, the previous status and assignee.
- `get_service_context` decodes only `type="service"` tokens (required claims `exp`, `iat`, `sub`, `tid`, `jti`),
  loads the client by `client_id`, refuses it when revoked or bound to another tenant, loads the active tenant and
  intersects the token's scopes with the client's current scopes.
- The token route is `async` to read form or JSON bodies; database work runs in the thread pool.

---

## Related

- [SPEC.md](SPEC.md), [DATABASE.md](DATABASE.md), [SECURITY.md](SECURITY.md)

_Last reviewed: 2026-10-16 (static review of the working tree)._
