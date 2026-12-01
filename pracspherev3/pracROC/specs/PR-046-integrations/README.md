# PR-046-integrations — README.md

## Overview

**PR-046 — Integrations** gives PracROC a tenant-scoped register of its connections to external systems: which integrations a tenant has configured (MCA, e-mail, SMS, WhatsApp, Tally and other accounting platforms, Google Drive, OneDrive, Dropbox, webhooks, generic API clients), where the credentials for each live (as opaque references, never the secret itself), whether the connection is enabled and healthy, which synchronisation runs were recorded against it and how its status moved over time.

The master plan describes the batch as "prepare adapters for MCA, Email, SMS, WhatsApp, Tally, accounting platforms, Google Drive, OneDrive, Dropbox, Webhooks, API clients". As built on 2026-10-03 the batch delivers the **connection register only**: three tables, a nine-route CRUD router under `/api/v1/integrations`, a read-only dashboard and a read-only details screen. The adapter packages under `backend/app/integrations/` are empty placeholders, no outbound call is made to any provider, and a "run" is a record written by an API caller, not a job executed by the platform. The earlier stub for this folder said "this batch does not store raw secrets and does not claim live third-party connectivity until separately configured"; both statements remain the intent, and the first one is only partly enforced (see Known Gaps 3).

Each document in this folder states the target (what the batch must deliver) and records what exists in the working tree as of the static review on 2026-10-03. Nothing was executed.

---

## Specification ID

```text
PR-046
```

Requirement code used in this folder: `INT` (for example `REQ-INT-BE-001`).

---

## Status

| Area | Status | Evidence path |
| --- | --- | --- |
| Integration connections (tenant-scoped, unique code per tenant) | Built | `backend/app/models/integration_connection.py` |
| Credential / OAuth / webhook references stored as opaque strings and masked in responses | Built | `backend/app/schemas/integrations.py` (`MASKED_REFERENCE`, `IntegrationConnectionRead._mask_reference`) |
| PATCH ignores a masked value echoed back by a form | Built | `backend/app/api/v1/integrations.py:update_integration` |
| Sync runs linked to a connection | Built | `backend/app/models/integration_run.py` |
| Integration history (status transitions, run creation, manual events) | Built | `backend/app/models/integration_history.py`; written by `create_integration`, `update_integration`, `create_run` |
| Migration `0046_integrations` | Built | `backend/migrations/versions/0046_integrations.py` |
| REST API (9 routes) registered under `/api/v1` | Built | `backend/app/api/v1/integrations.py`; `backend/app/api/router.py` line 136 |
| Tenant-wide recent-runs feed with status filter and `limit` | Built | `list_tenant_runs` (`GET /api/v1/integrations/runs`) |
| Controlled vocabularies for `integration_type`, connection `status`, run `status`, `run_type`, `direction`, `event_type` | Planned | Columns are free-text `String`; the router only upper-cases values |
| Connection / run state machines | Planned | `update_integration` and `create_run` accept any status string |
| Provider adapters (MCA, e-mail, SMS, WhatsApp, Tally, accounting, Drive, OneDrive, Dropbox, webhooks) | Planned | `backend/app/integrations/{mca,email,sms,storage,accounting,webhooks}/` hold only `__init__.py`, `.gitkeep` and 2-line comment files |
| Secret store / encryption behind the references | Planned | No code resolves a reference; `backend/app/core/redis.py` and `backend/app/utils/*` are placeholders |
| Background execution of runs, retries, schedules | Planned | `backend/app/workers/*` are placeholders |
| Integrations Dashboard | Partial | `frontend/src/pages/integrations/IntegrationsDashboardPage.tsx` — wired, read-only, no actions, no loading/error state |
| Integration Details | Partial | `frontend/src/pages/integrations/IntegrationDetailsPage.tsx` — wired, read-only |
| Tally Integration screen | Planned | `frontend/src/pages/integrations/TallyIntegrationPage.tsx` renders `PendingScreen` |
| Frontend API client (read functions only) | Partial | `frontend/src/api/integrations.ts` — no create/update calls, no tenant-wide runs call |
| Backend tests | Partial | `backend/tests/test_integration_models.py` (3 model tests); 4 router/schema tests in `backend/tests/test_access_ai_review_and_secrets.py` |
| Frontend tests | Partial | No unit test; `frontend/e2e/pr053-critical-navigation.spec.ts` only smoke-loads `#integrations` |

---

## Scope

- Tenant-scoped integration connections: code, name, type, provider, base URL, API version, opaque references to externally held credentials / OAuth grants / webhook secrets, scopes and configuration as JSON text, status, enabled flag, last-connected / last-sync / next-sync timestamps, owner reference, last error, notes.
- Sync runs per connection: run type, direction, status, started / completed timestamps, request and response references, input and result metadata as JSON text, record counters, error code and message, external reference, notes.
- Integration history per connection: event type, from / to status, event time, related reference type and id, notes; written automatically on creation, status change and run creation, and appendable by administrators.
- Target vocabularies (from the original stub, not enforced in code): integration types `API, WEBHOOK, OAUTH, EMAIL, CALENDAR, STORAGE, ACCOUNTING, COMMUNICATION, GOVERNMENT, OTHER`; connection statuses `DRAFT, CONNECTED, DEGRADED, ERROR, DISCONNECTED, DISABLED`; run statuses `PENDING, RUNNING, SUCCEEDED, PARTIAL, FAILED, CANCELLED`.
- Dashboard and details screens under `#integrations`; a Tally screen under `#integrations/tally`.
- Target: provider adapters in `backend/app/integrations/<provider>/` behind a common interface, invoked by workers, never by UI code.

## Out of Scope

- Any live call to a third-party API, OAuth authorisation-code flow, webhook signature verification or inbound webhook endpoint.
- Storage of raw passwords, API keys, OAuth tokens or webhook secrets in PracROC tables (the columns hold references only; see SECURITY.md for what the code does and does not enforce).
- MCA connection profiles, sync jobs and snapshots — these have their own tables (`mca_connections`, `mca_sync_jobs`, `mca_snapshots`, `mca_sync_history`) in [PR-033-mca-integration](../PR-033-mca-integration/README.md).
- E-mail / SMS / WhatsApp message records and templates ([PR-037-communications](../PR-037-communications/README.md)); automation rules that would trigger a run ([PR-045-automation](../PR-045-automation/README.md)); document storage ([PR-013-documents](../PR-013-documents/README.md)); financial statement import that a Tally adapter would feed ([PR-031-financial-statements](../PR-031-financial-statements/README.md)).
- Permission codes and role catalog ([PR-047-enterprise-rbac](../PR-047-enterprise-rbac/README.md)); a central audit log ([PR-048-audit-security](../PR-048-audit-security/README.md)).

---

## Dependencies

Upstream (this batch builds on):

- [PR-001-foundation](../PR-001-foundation/README.md) — app bootstrap, error body, `TimestampMixin`, naming convention.
- [PR-002-authentication](../PR-002-authentication/README.md) — Bearer JWT, `get_current_user`.
- [PR-003-tenancy](../PR-003-tenancy/README.md) — `X-Tenant-ID`, `TenantContext`, `tenants` table (FK target of every table here).
- [PR-045-automation](../PR-045-automation/README.md) — previous Alembic revision `0045_automation`.

Downstream (rely on this batch):

- [PR-047-enterprise-rbac](../PR-047-enterprise-rbac/README.md) — revision `0047_enterprise_rbac` has `down_revision = "0046_integrations"`; the target authorization model for this router.
- [PR-048-audit-security](../PR-048-audit-security/README.md) — target home of the central audit trail that integration mutations must feed.
- [PR-049-observability](../PR-049-observability/README.md) — integration run failures are an input to platform health reporting.
- [PR-053-integration-e2e-hardening](../PR-053-integration-e2e-hardening/README.md) — `backend/tests/test_integration_hardening.py` asserts that `backend/app/api/v1/integrations.py` exists.
- Future adapter batches for MCA (PR-033 interface), Tally, storage providers and messaging providers will read connections from this register.

---

## As-Built Implementation Map

| Layer | Path | Notes |
| --- | --- | --- |
| Models | `backend/app/models/integration_connection.py` | `IntegrationConnection`, table `integration_connections` |
| Models | `backend/app/models/integration_run.py` | `IntegrationRun`, table `integration_runs` |
| Models | `backend/app/models/integration_history.py` | `IntegrationHistory`, table `integration_history` |
| Model registry | `backend/app/models/__init__.py` lines 271–273 | imports the three classes |
| Migration | `backend/migrations/versions/0046_integrations.py` | revision `0046_integrations`, revises `0045_automation` |
| Schemas | `backend/app/schemas/integrations.py` | 7 Pydantic models + `MASKED_REFERENCE` / `mask_reference` |
| Router | `backend/app/api/v1/integrations.py` | 9 routes, `require_admin`, `get_integration_or_404` |
| Router registration | `backend/app/api/router.py` lines 54, 136 | `include_router(integrations_router, prefix=settings.api_prefix)` |
| Adapter packages (placeholders) | `backend/app/integrations/{accounting,email,mca,sms,storage,webhooks}/` | no logic |
| Frontend API client | `frontend/src/api/integrations.ts` | 3 types, 4 read functions |
| Frontend pages | `frontend/src/pages/integrations/IntegrationsDashboardPage.tsx` | wired |
| Frontend pages | `frontend/src/pages/integrations/IntegrationDetailsPage.tsx` | wired |
| Frontend pages | `frontend/src/pages/integrations/TallyIntegrationPage.tsx` | `PendingScreen` |
| Routes | `frontend/src/App.tsx` lines 253–254 (`staticRoutes`), 443–444 (`patternRoutes`) | `#integrations`, `#integrations/tally`, `#integrations/<id>` |
| Sidebar | `frontend/src/app/navigation.ts` lines 295–305 | group `integrations`, icon `Plug` |
| Tests | `backend/tests/test_integration_models.py` | 3 tests |
| Tests | `backend/tests/test_access_ai_review_and_secrets.py` | 4 tests on masking and tenant-run listing |
| Generator script | `scripts/P046.ps1` | original batch record; working tree is authoritative |

---

## Known Gaps

1. **No adapters.** Every package under `backend/app/integrations/` is empty; there is no common adapter interface, no provider client and no code that reads a connection to perform work. Runs are inserted by API callers with whatever status they choose.
2. **Free-text vocabularies and no state machine.** `integration_type`, connection `status`, run `run_type` / `direction` / `status` and history `event_type` are `String` columns; the router upper-cases them and otherwise accepts any value. `DISABLED` status and `enabled=false` are independent and can contradict each other.
3. **Secrets are references by convention only.** Nothing checks that `credential_reference`, `oauth_connection_reference` or `webhook_reference` is a pointer rather than the secret itself; `config_json`, `scopes_json`, `notes`, `error_message` and run metadata columns are returned unmasked and could carry secrets. No secret store, encryption or reference resolver exists.
4. **History is incomplete and actor-less.** `integration_history` rows record no user; `enabled` toggles, reference rotation, configuration edits and run status changes write no history; there is no central audit log (`backend/app/audit/*` are placeholders).
5. **Frontend is read-only.** No Add Integration, Configure, Test Connection, Sync Now or View Logs action; the API client has no create/update/tenant-runs functions; the dashboard has no loading, empty or error state, no type/status/last-sync filters, and uses `window.location.hash` directly instead of `navigate`; the Tally screen is a placeholder.
6. **Unbounded lists and thin tests.** `list_integrations`, `list_runs` and `list_history` return every row with no pagination (flagged in `docs/audits/pr057-performance-query-hardening.md`); there are no live-database API, tenant-isolation or authorization tests, and the only frontend test is a PR-053 Playwright navigation smoke that loads `#integrations`.
7. **Model / migration drift.** Indexes `ix_integration_connections_status`, `ix_integration_connections_enabled` and `ix_integration_runs_status` exist only in the migration, not on the models; `HttpUrl` is imported but unused in the schema module.

---

## Mock Screens

| Screen | Image | Prompt | Built page |
| --- | --- | --- | --- |
| Integrations Dashboard | `specs/mockscreens/22-integrations/22.1 integrations-dashboard.png` | `specs/mockscreens/prompts/22-integrations/integrations-dashboard.md` | `IntegrationsDashboardPage.tsx` (partial: summary cards + table; no filters or actions) |
| MCA Integration | `specs/mockscreens/22-integrations/22.2 mca-integration.png` | `specs/mockscreens/prompts/22-integrations/mca-integration.md` | Owned by PR-033 (`#mca-integration`), listed in this sidebar group |
| Tally Integration | `specs/mockscreens/22-integrations/22.3 tally-integration.png` | `specs/mockscreens/prompts/22-integrations/tally-integration.md` | `TallyIntegrationPage.tsx` (`PendingScreen`) |

---

## Document Index

| File | Content |
| --- | --- |
| [README.md](README.md) | This overview, status, gaps and map |
| [SPEC.md](SPEC.md) | Domain model, lifecycles, architecture, platform-rule compliance, definition of done |
| [REQUIREMENTS.md](REQUIREMENTS.md) | `REQ-INT-*` requirements with Built / Partial / Planned status |
| [ACCEPTANCE.md](ACCEPTANCE.md) | Acceptance criteria, verification commands, sign-off table |
| [API.md](API.md) | The 9 routes, schemas, errors, examples, planned endpoints |
| [DATABASE.md](DATABASE.md) | Column tables, keys, indexes, tenant isolation, integrity gaps |
| [FRONTEND.md](FRONTEND.md) | Routes, sidebar, screens, API calls, mock-screen mapping, gaps |
| [BACKEND.md](BACKEND.md) | Module layout, handlers, rules enforced, history recording, planned service layer |
| [SECURITY.md](SECURITY.md) | Authentication, tenant isolation, authorization matrix, secret handling, threats |
| [TESTING.md](TESTING.md) | Test inventory, coverage gaps, required tests, commands |
| [MIGRATION.md](MIGRATION.md) | Revision `0046_integrations`, objects created, downgrade, commands |
| [CHECKLIST.md](CHECKLIST.md) | Static-review checklist with runtime items left open |

---

## Related Documentation

- `docs/architecture/integration-layer.md` — adapter layer: current implementation and target design.
- `docs/api/webhooks.md` — webhook conventions (none of which are implemented in this batch).
- `docs/mca/integration-boundaries.md` — boundary between compliance logic and MCA automation.
- `docs/security/encryption.md`, `docs/security/audit-logging.md` — where secret handling and audit targets are described.
- Root `SECURITY.md` — platform authentication, tenant isolation and HTTP hardening that this module inherits.
- Root `DESIGN.md` — design system the dashboard and details screens must follow.
- `docs/audits/pr056-security-auth-hardening.md`, `docs/audits/pr057-performance-query-hardening.md`, `docs/audits/pr058-frontend-ux-accessibility.md` — hardening findings that name this module's files.
