# ADR-INT-001: PracSphere Product Integration Platform

Status: Accepted for v1 contract; PracWorkOS consumer implementation not yet accepted
Date: 2026-10-16
Contract: `pracROC/docs/integration/pracsphere-integration-contract-v1.md` (single source of truth; not copied here)

## Context

PracROC holds statutory compliance items, work tasks and filings. Firms using PracWorkOS need that work to appear as office tasks in their Office workspace, with the statutory status staying authoritative in PracROC. More PracSphere products will integrate the same way.

## Decision

PracSphere products integrate through a shared platform layer, not point-to-point links:

| Concern | Decision |
| --- | --- |
| Asynchronous change propagation | Transactional outbox in each producer, relayed to a Redis Streams broker (`pracsphere:events:v1`) |
| Event format | CloudEvents 1.0, structured mode, one `ce` field per stream entry |
| Event content | Thin: identifiers, status and dates only |
| Synchronous reads | Versioned producer API under `/api/v1/integration` |
| Machine authentication | OAuth2 client-credentials, tenant-bound, short-lived service JWT |
| Write-back | None in v1 |
| Correlation | `X-Request-ID` / `X-Correlation-ID` on HTTP; `correlationid` on every event |
| Reconciliation | Every consumer can rebuild state from the producer's `changes` API |

Rejected: shared databases, EDI, distributed transactions, fat events carrying personal data, direct product-to-product webhooks. Webhooks remain for external third parties (`spec/19-api-contracts/28-webhooks-and-external-integrations.md`).

## Consequences for PracWorkOS

- A connection is configured per organization: producer tenant, API base URL, service client credentials (secret stored encrypted, write-only), target Office workspace and a run-as user who holds `office.task.manage` there.
- A control-plane routing table maps (provider, producer tenant) to organization and connection so an event can be routed before the tenant scope is bound. It holds identifiers only and is not under row-level security; every other integration table is organization-scoped with forced RLS.
- Each external record maps to at most one local office task through a unique external link. PracROC is the system of record for completion: `DONE`/`CANCELLED` close the task; `OPEN`/`IN_PROGRESS` never reopen a task a person closed.
- Inbound changes are applied through `OfficeCoreService`, never by writing office tables directly.
- PracWorkOS may publish its own events to the stream only for explicitly allowlisted event types.
- Organization permissions `integration.connection.read` and `integration.connection.manage` guard connection administration.

## Out of scope (tracked as platform work)

Central identity provider (OIDC/SAML plus SCIM), API gateway, client/company master registry, consumer-driven contract tests, a broker other than Redis.

## Rollback

Disable the connection (its routing row is disabled, so its events are logged, dropped and acknowledged) or stop the consumer and reconciliation processes. Office tasks already created remain ordinary tasks. The migration `integration_hub_0001` has a downgrade that drops the integration tables and permissions.
