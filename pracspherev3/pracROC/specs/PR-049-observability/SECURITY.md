# PR-049-observability — SECURITY.md

## 1. Purpose

Security posture of the observability batch as built on 2026-10-03: how callers are authenticated,
how every query is tenant-scoped, who may write, what sensitive data telemetry can carry, what is
audited, and the gaps. Stays consistent with root `SECURITY.md`; platform-wide controls (JWT
handling, throttling, security headers, CORS) are referenced, not restated.

---

## 2. Authentication

- Every one of the 14 routes depends on `get_tenant_context`, which depends on `get_current_user`
  (`backend/app/api/deps.py`): a valid Bearer access token is required; 401 otherwise.
- The health probes `GET /health`, `GET /api/v1/health`, `/live`, `/ready` are deliberately
  unauthenticated (orchestrator probes) and return no tenant or configuration data; the readiness
  failure body is the fixed `{"checks": {"database": "unavailable"}}`.
- `GET /api/v1/settings/system-health` requires tenant membership "only so the probe is not public"
  (docstring in `settings.py`); its result is platform-wide and identical for every tenant.

---

## 3. Tenant isolation

| Query | Scoping |
|---|---|
| All eight `select()` statements in the router (six list queries, `get_service_or_404`, the `update_alert` lookup) | `.where(<Model>.tenant_id == context.tenant.id)` (or the `tenant_id` argument) as a predicate |
| `get_service_or_404` | `id == service_id AND tenant_id == tenant_id` |
| `update_alert` lookup | `id == alert_id AND tenant_id == context.tenant.id` |
| Inserts | `tenant_id=context.tenant.id` set by the handler; no schema accepts `tenant_id` |
| Cross-record references | `service_id` on metric / error / alert creation is resolved through `get_service_or_404` in the caller's tenant → 404 for foreign IDs |
| Query-string `service_id` on list routes | not validated, but the tenant predicate already excludes foreign rows, so the result is simply empty |

`backend/tests/test_observability_tenant_isolation.py` asserts the five tenant predicates exist in
the source text. There is no database-level composite FK or row-level security; isolation is
application-level (see `DATABASE.md` §10).

Design note: telemetry about the shared platform (API, database, Redis, storage) is stored per
tenant, so the same service may exist in many tenants with different states. A platform-operator
scope (superuser, cross-tenant) is Planned.

---

## 4. Authorization matrix

| Action | Required as built | Target |
|---|---|---|
| List / read services, metrics, jobs, errors, alerts, history | tenant membership (any role) | `observability.read` permission (PR-047) or role tier; consider restricting error / history reads to admins because of PII |
| Create service, metric, job run, error, alert | `require_observability_admin`: `owner` / `admin` / `superuser` | `observability.manage` |
| Update service, update alert | same | `observability.manage`; acknowledge / resolve may be delegated to an on-call role |
| Delete anything | no route | none planned (append-only); purge by retention job only |
| Read `/api/v1/settings/system-health` | tenant membership | unchanged |
| Read `/health*` probes | none | unchanged |

`require_observability_admin` is a plain role-name check; it does not consult `rbac_roles` /
`rbac_permissions` and no `observability.*` code exists. PR-056's audit lists this file under
"privileged membership-role bypass/guard present; confirm this is intentional" (INFO).

---

## 5. Sensitive data and PII

Telemetry columns that can hold personal or secret data, all stored verbatim:

| Column | Risk |
|---|---|
| `observability_errors.message`, `error_message` on job runs | exception text may embed email addresses, DINs, PANs, file names, SQL fragments |
| `observability_errors.user_reference`, `request_reference`, `route_reference` | identifies a person's action and path |
| `observability_errors.metadata_json`, `observability_alerts.details_json`, `observability_metrics.dimensions_json` | arbitrary free text; could include tokens if a caller is careless |
| `observability_services.endpoint_reference` | may embed credentials in a URL |
| `assigned_to_reference`, `owner_reference` | names / emails as free text |

Mitigations as built: none in the module. Mitigations in logging (built): `core/logging.py`
redacts `extra=` keys containing `password`, `secret`, `token`, `authorization`, `cookie`, `api_key`;
`core/middleware.py` logs the path without the query string; `core/exceptions.py` strips the
submitted `input` from 422 bodies and never returns exception text on 500.

Planned: apply the same key-based redaction to `*_json` payloads on write; reject
`endpoint_reference` values containing `@` user-info or `?`; cap `message` length; restrict
error / history reads to admins; retention purge.

---

## 6. Audit requirements

- Built: `observability_history` rows for `SERVICE_CREATED`, `SERVICE_HEALTH_CHANGED`,
  `ALERT_CREATED`, `ALERT_STATUS_CHANGED` (no actor, no `event_at`).
- Planned: history for metric / job / error creation and for non-status alert edits; actor
  (`user_id`, membership) on history; a PR-048 `SecurityAuditEvent` for every observability
  administration call; DB-level immutability of `observability_history`.

---

## 7. Input validation

- Pydantic: lengths on every string field, `uptime_percent` 0–100, non-negative latencies /
  durations / counters, `attempt_number ≥ 1`, UUID typing on `service_id` and path IDs.
- Router: upper-casing only; no allow-list for status / severity / environment / component values.
- Free-text search `q` is passed to `ilike` through bound parameters (`f"%{q.strip()}%"`): no SQL
  injection, but `%` / `_` wildcards inside `q` are not escaped (functional, not security, concern).
- `*_json` fields are not parsed; invalid JSON is stored.
- No request-size limit specific to telemetry posts; relies on server defaults.

---

## 8. Module-specific rules

- **Request correlation.** A caller may supply `X-Request-ID`; it is used only if it matches
  `^[A-Za-z0-9._-]{8,128}$`, preventing log injection through the header. The ID is echoed on every
  response and placed in `error.request_id`, so support staff can locate the log line without the
  client revealing anything else.
- **No secrets in probes.** `probe_redis` / `probe_storage` open a TCP connection only; they do not
  authenticate and never return the configured URL.
- **Logs are the only error sink.** Stack traces go to stderr via the JSON handler; nothing persists
  them, so log transport and retention are outside the application (deployment concern).
- **Evidence immutability** applies to history rows (Planned), not to telemetry rows, which may be
  purged.

---

## 9. Threats and mitigations

| Threat | Mitigation as built | Gap |
|---|---|---|
| Cross-tenant read of telemetry | tenant predicate on every query | none at DB level |
| Member forging health / alerts | admin guard on all writes | role-name check, no permission code |
| Telemetry flood (DoS via POSTs) | admin-only writes | no rate limit, no size cap, unbounded tables |
| PII leakage through error text | none in module | redaction / minimisation Planned |
| Log injection via headers | request-ID regex; JSON encoding of log fields | — |
| Secret leakage in logs | key-based redaction; query string dropped | value-pattern scanning not done |
| Information disclosure via probes | fixed bodies; 1 s timeout; no auth data | `/api/v1/health` reveals service name only |
| Stale health mistaken for live | none | UI should show `last_check_at` age; probe recorder Planned |
| Tampering with history | application-only append | DB immutability Planned |

---

## 10. Security gaps

1. Role-tier guard instead of RBAC permission codes; reads open to every member including error
   records with PII.
2. No vocabulary validation; arbitrary strings become statuses.
3. No redaction or size limits on stored telemetry; no retention.
4. History lacks actor and immutability; no `SecurityAuditEvent` for admin actions.
5. No rate limiting on telemetry writes.
6. Per-tenant storage of platform-wide facts invites inconsistency and over-sharing of operational
   detail with tenant admins (environment names, endpoints, versions).
7. `.env.example` omits `LOG_LEVEL` / `LOG_FORMAT`, so operators are not told the settings exist;
   when unset the defaults from `backend/app/core/config.py` (`INFO` / `json`) apply, which is the
   safe choice, but a deployment that sets them elsewhere (for example `LOG_LEVEL=DEBUG`) gets no
   documented guidance.
