# PR-005-client-management — README.md

## Overview

**PR-005 — Client Management** creates the client layer of PracROC: the record of the professional-services client
that a CA / CS firm (the tenant) serves, the group the client belongs to, the people to contact at that client, and
the engagements the firm has agreed to deliver for it, with the team assigned to each engagement.

A client is a commercial relationship, not a legal person registered with the MCA. The companies, LLPs and other legal
entities that the firm manages for a client are held in the entity master delivered by
[PR-006-entity-master](../PR-006-entity-master/README.md), which points back to the client through the nullable foreign
key `entities.client_id`. One client may own or be linked to many entities, and an entity may exist without a client.

The original batch (`scripts/P005.ps1`) delivered four tables, ten endpoints and three wired screens. Later work in the
working tree (revision `0052_clients_workspace` and the matching router and page changes) added group attributes, a
service package, contact communication preference, engagement entity / partner / progress / team, five more endpoints
and three more wired screens. The module now has five tables, fifteen endpoints and six wired screens. Audit history,
permission-code authorization, pagination, a service catalogue and HTTP-level tests are still missing.

---

## Specification ID

```text
PR-005
```

Requirement code used in this folder: `CLM` (for example `REQ-CLM-API-003`).

---

## Status

| Area | Status | Evidence path |
|---|---|---|
| Client master (create, list, read, update, archive via status) | Built | `backend/app/api/v1/clients.py`, `backend/app/models/client.py` |
| Client groups (list with counts, create, update) | Built | `backend/app/api/v1/clients.py`, `backend/app/models/client_group.py`; no delete |
| Client contacts (per-client list / create, tenant-wide list, update) | Built | `backend/app/api/v1/clients.py`, `backend/app/models/client_contact.py`; no delete |
| Client engagements (per-client list / create, tenant-wide list, update, team) | Built | `backend/app/api/v1/clients.py`, `backend/app/models/client_engagement.py`, `client_engagement_member.py` |
| Services catalogue | Planned | Only free-text `client_engagements.service_type` and `clients.service_package` |
| Assigned staff validated against tenant membership | Partial | `validate_members` checks membership existence, not `is_active` |
| Entity relationships | Built | `entities.client_id` (PR-006); `client_engagements.entity_id` validated to the same client |
| Database schema and migrations | Built | `backend/migrations/versions/0005_client_management.py`, `0052_clients_workspace.py` |
| Tenant isolation on queries | Built | every statement in `clients.py` filters on `tenant_id` |
| Authorization | Partial | local `require_client_admin` (owner / admin / superuser); no permission codes |
| Audit trail of client changes | Planned | no history table, no audit-log write |
| Six client screens | Built | `frontend/src/pages/clients/*.tsx`, all wired; no permission-aware UI |
| Backend tests | Partial | model tests and handler-level fake-session tests; no HTTP or database tests |
| Frontend tests | Planned | none for client pages; one Playwright smoke route |

---

## Scope

- Client groups: tenant-unique name, description, category, assigned partner, status.
- Clients: generated client code, name, type, status, PAN, GSTIN, email, phone, address, country, optional group,
  optional assigned manager, notes, service package.
- Client contacts linked to one client, with a single primary contact per client and a communication preference.
- Client engagements linked to one client and optionally one of its entities: service type, financial-year label,
  dates, owner, partner, team, billing basis / amount / status, progress.
- Tenant-scoped REST API for the above and the six screens under the Clients sidebar group.
- Alembic migrations `0005_client_management` and `0052_clients_workspace`; model and handler tests.

---

## Out of Scope

- Legal entities, CIN / LLPIN, registered office and MCA master data — [PR-006-entity-master](../PR-006-entity-master/README.md) onwards; company-master history (also created by revision 0052) — [PR-007-company-master](../PR-007-company-master/README.md).
- Documents and document requests — [PR-013-documents](../PR-013-documents/README.md) (read here only for the pending-request count).
- Tasks and workflow on an engagement — [PR-016-workflow-tasks](../PR-016-workflow-tasks/README.md).
- Invoices and outstanding amounts — [PR-038-billing](../PR-038-billing/README.md) (read by Client Details only).
- Communication history — [PR-037-communications](../PR-037-communications/README.md) (read here only for last communication time).
- Client-facing portal logins — [PR-040-client-portal](../PR-040-client-portal/README.md). A client contact is not a user.
- Fine-grained permissions — [PR-047-enterprise-rbac](../PR-047-enterprise-rbac/README.md).

---

## Dependencies

Upstream:

| Spec | What is used |
|---|---|
| [PR-001-foundation](../PR-001-foundation/README.md) | FastAPI app, `Base` and `TimestampMixin`, error format, React shell and UI primitives |
| [PR-002-authentication](../PR-002-authentication/README.md) | Bearer JWT, `get_current_user`, `users` table |
| [PR-003-tenancy](../PR-003-tenancy/README.md) | `tenants`, `X-Tenant-ID`, `get_tenant_context`, `membership_role` |
| [PR-004-users-access](../PR-004-users-access/README.md) | `tenant_memberships` (used by `validate_members`); `/api/v1/access/members` feeds the staff selects |
| [PR-006-entity-master](../PR-006-entity-master/README.md) | `entities` table referenced by `client_engagements.entity_id` (revision 0052) |
| [PR-013-documents](../PR-013-documents/README.md), [PR-037-communications](../PR-037-communications/README.md) | Tables read by `GET /client-contacts` aggregates |

Downstream:

| Spec | What it uses |
|---|---|
| [PR-006-entity-master](../PR-006-entity-master/README.md) | `entities.client_id` → `clients.id` (`SET NULL`); `validate_client` in `backend/app/api/v1/entities.py` |
| [PR-013-documents](../PR-013-documents/README.md) | `documents.client_id`, `document_requests.client_id` → `clients.id` (`SET NULL`) |
| Dashboard, global search, MIS | `DashboardPage.tsx` calls `listClients()`; `backend/app/api/v1/search.py` and `backend/app/services/reports/company_mis.py` read `Client` |
| [PR-053-integration-e2e-hardening](../PR-053-integration-e2e-hardening/README.md) | `test_integration_hardening.py` requires `clients.py`; the Playwright smoke spec loads `#clients` |

---

## As-Built Implementation Map

| Layer | Path |
|---|---|
| Models | `backend/app/models/client_group.py`, `client.py`, `client_contact.py`, `client_engagement.py`, `client_engagement_member.py` |
| Model registry | `backend/app/models/__init__.py` |
| Migrations | `backend/migrations/versions/0005_client_management.py`, `backend/migrations/versions/0052_clients_workspace.py` |
| Schemas | `backend/app/schemas/client.py` |
| Service helper | `backend/app/services/client_service.py` (`next_client_code`) |
| Router | `backend/app/api/v1/clients.py` (registered in `backend/app/api/router.py` under `/api/v1`) |
| Frontend API client | `frontend/src/api/clients.ts` |
| Pages (all wired) | `frontend/src/pages/clients/ClientsPage.tsx`, `AddClientPage.tsx`, `ClientDetailsPage.tsx`, `ClientGroupsPage.tsx`, `ContactsPage.tsx`, `ClientEngagementsPage.tsx` |
| Page helpers | `frontend/src/pages/clients/components/EngagementForm.tsx`, `frontend/src/pages/clients/constants.ts` |
| Routes / sidebar | `frontend/src/App.tsx`, `frontend/src/app/navigation.ts` (group `clients`) |
| Backend tests | `backend/tests/test_client_models.py`, `backend/tests/test_client_service.py`, `backend/tests/test_clients_workspace.py` |
| Generator script | `scripts/P005.ps1` (record of the original batch; the working tree is authoritative) |

---

## Known Gaps

1. No service catalogue: `service_type` and `service_package` are free text; the UI upper-cases service types on
   create but the API does not.
2. `validate_members` accepts deactivated tenant members as manager, partner, owner or team member.
3. No audit trail: no history row, audit entry, `created_by` or `updated_by` for any write, including archive and team changes.
4. Authorization is role-name based (`require_client_admin`); no `clients.*` permission code is seeded or checked.
5. List endpoints are unbounded (no pagination); the UI loads full lists and filters in the browser.
6. Status, type and preference values are normalised but not validated; `PATCH /clients/{client_id}` does not
   normalise `status` or `client_type` at all.
7. Uniqueness conflicts (duplicate group name, concurrent client-code generation) return 500 instead of 409.
8. `PATCH /clients/{client_id}` accepts `null` for `name`, `client_type`, `status`, `country` and fails with 500.
9. No delete or archive endpoint; archive is `PATCH status=ARCHIVED` with no reason and no read-only enforcement.
10. No server-side format validation for PAN, GSTIN, email, phone or PIN (client-side checks on Add Client only).
11. `ClientContactCreate` has no `status`; the Contacts screen's status choice on add is silently ignored.
12. Revision `0052_clients_workspace` also creates the PR-007 `company_master_history` table, coupling their downgrades.
13. Tests: no HTTP-level, database or migration tests; nine of fifteen handlers have no test; `next_client_code` is
    untested; no frontend tests.
14. No permission-aware UI; write actions and CSV export are shown to every member.

---

## Mock Screens

| Screen | Image | Prompt | Implemented by |
|---|---|---|---|
| Add Client | `specs/mockscreens/02-clients/2.1 add-client.png` | `specs/mockscreens/prompts/02-clients/add-client.md` | `AddClientPage.tsx` (wired) |
| Client Details | `specs/mockscreens/02-clients/2.2 client-details.png` | `specs/mockscreens/prompts/02-clients/client-details.md` | `ClientDetailsPage.tsx` (wired) |
| Client Engagements | `specs/mockscreens/02-clients/2.3 client-engagements.png` | `specs/mockscreens/prompts/02-clients/client-engagements.md` | `ClientEngagementsPage.tsx` (wired) |
| Client Groups | `specs/mockscreens/02-clients/2.4 client-groups.png` | `specs/mockscreens/prompts/02-clients/client-groups.md` | `ClientGroupsPage.tsx` (wired) |
| Clients List | `specs/mockscreens/02-clients/2.5 clients-list.png` | `specs/mockscreens/prompts/02-clients/clients-list.md` | `ClientsPage.tsx` (wired) |
| Contacts | `specs/mockscreens/02-clients/2.6 contacts.png` | `specs/mockscreens/prompts/02-clients/contacts.md` | `ContactsPage.tsx` (wired) |

---

## Document Index

| File | Contents |
|---|---|
| [README.md](README.md) | This overview, status, implementation map and known gaps |
| [SPEC.md](SPEC.md) | Domain model, business rules, architecture and definition of done |
| [REQUIREMENTS.md](REQUIREMENTS.md) | Numbered `REQ-CLM-*` requirements with Built / Partial / Planned status |
| [ACCEPTANCE.md](ACCEPTANCE.md) | Acceptance criteria, verification commands and sign-off table |
| [API.md](API.md) | The fifteen endpoints as built, payloads, status codes and planned endpoints |
| [DATABASE.md](DATABASE.md) | The five tables, keys, indexes and integrity gaps |
| [FRONTEND.md](FRONTEND.md) | Routes, the six screens, API calls and mock-screen mapping |
| [BACKEND.md](BACKEND.md) | Models, schemas, router handlers and helpers, enforced rules |
| [SECURITY.md](SECURITY.md) | Tenant isolation, authorization matrix, PII and threats |
| [TESTING.md](TESTING.md) | Test inventory, coverage gaps and required tests |
| [MIGRATION.md](MIGRATION.md) | Revisions `0005_client_management` and `0052_clients_workspace`, objects and downgrade |
| [CHECKLIST.md](CHECKLIST.md) | Implementation checklist with statically verified items ticked |
| [BATCH_STATUS.md](BATCH_STATUS.md) | Original completion checks written by `scripts/P005.ps1` |

---

## Related Documentation

- [docs/architecture/multi-tenancy.md](../../docs/architecture/multi-tenancy.md) — tenant context and isolation model
- [docs/database/tenancy.md](../../docs/database/tenancy.md) — `tenant_id` conventions
- [docs/database/entity-model.md](../../docs/database/entity-model.md) — how entities relate to clients
- [docs/security/authorization.md](../../docs/security/authorization.md) — role and permission checks
- [docs/api/errors.md](../../docs/api/errors.md) and [docs/api/pagination.md](../../docs/api/pagination.md) — API conventions
- [docs/product/terminology.md](../../docs/product/terminology.md) — client versus entity vocabulary
- [docs/audits/pr057-performance-query-hardening.md](../../docs/audits/pr057-performance-query-hardening.md) and
  [docs/audits/pr058-frontend-ux-accessibility.md](../../docs/audits/pr058-frontend-ux-accessibility.md) — audit findings that name this module
- [DESIGN.md](../../DESIGN.md) — visual language and shared UI primitives
- [SECURITY.md](../../SECURITY.md) — platform security behaviour and known gaps
