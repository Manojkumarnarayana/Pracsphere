# PR-005-client-management — SECURITY.md

## 1. Purpose

This document states the security rules for client management, how the code in `backend/app/api/v1/clients.py`
meets them today, and where it does not. It is consistent with the platform policy in root
[SECURITY.md](../../SECURITY.md). The original batch rules were:

- Active authentication is required.
- Active tenant context is required.
- Every query includes `tenant_id`.
- Client IDs alone must never bypass tenant isolation.
- Client create / update access is limited to tenant owner / admin in this batch.

All five are met by the code as read, across all fifteen routes. The sections below add detail and the remaining gaps.

---

## 2. Authentication

- Every route depends on `get_tenant_context`, which depends on `get_current_user` (`backend/app/api/deps.py`).
  Missing or non-Bearer header → `401 Authentication required`; bad or expired token → `401 Invalid access token`;
  missing or inactive user → `401 Invalid user`.
- There is no anonymous or API-key access to any client route.
- The frontend sends the token through the shared axios client and retries once after a refresh on 401
  (`frontend/src/api/client.ts`). Token storage in the browser is a platform-level item covered by root `SECURITY.md`.

---

## 3. Tenant isolation

### 3.1 Context

`X-Tenant-ID` is resolved by `backend/app/core/tenancy.py:get_tenant_context`. Missing header → 400, unknown or
inactive tenant → 404, no active membership (`get_membership` filters `is_active`) → 403. A platform superuser bypasses the membership check and receives
`membership_role = "superuser"`.

### 3.2 Query scoping

| Statement | Tenant filter |
|---|---|
| Group list, group lookup on update, `validate_group` | `ClientGroup.tenant_id` |
| Group counts (`group_member_counts`) | `clients.tenant_id`, plus `entities.tenant_id` / `client_engagements.tenant_id` on the joined tables |
| `list_clients`, `get_client_or_404`, `next_client_code` | `Client.tenant_id` |
| Tenant-wide contact list | `client_contacts.tenant_id` and `clients.tenant_id`; aggregates filter `communication_recipients.tenant_id`, `communication_messages.tenant_id`, `document_requests.tenant_id` |
| Contact lookups and per-client contact list | `ClientContact.tenant_id` (+ `client_id`) |
| Tenant-wide and per-client engagement lists, engagement lookup | `ClientEngagement.tenant_id` (+ `clients.tenant_id` on the join) |
| Team load, delete and insert | `ClientEngagementMember.tenant_id` |
| `validate_engagement_entity` | `Entity.tenant_id` and `Entity.client_id` |
| `validate_members` | `TenantMembership.tenant_id` |

Inserted rows take `tenant_id` from `context.tenant.id`; no request schema has a `tenant_id` field.

### 3.3 Identifier probing

A client, group, contact or engagement ID belonging to another tenant returns the same 404 as an ID that does not
exist (`Client not found`, `Client group not found`, `Contact not found`, `Engagement not found`).

### 3.4 Cross-tenant reference validation

| Reference | Validated | Result on failure |
|---|---|---|
| `group_id` on client create / update | Tenant | `400 Invalid client group` |
| `assigned_manager_id` on client create / update | Tenant membership | `400 Invalid assigned manager` |
| `assigned_partner_id` on group create / update | Tenant membership | `400 Invalid assigned partner` |
| `assigned_user_id`, `partner_user_id` on engagement create / update | Tenant membership | `400 Invalid engagement owner or partner` |
| `team_user_ids` on engagement create / update | Tenant membership | `400 Invalid team member` |
| `entity_id` on engagement create / update | Tenant and same client | `400 Invalid entity` |
| `client_id` in sub-resource paths | Tenant | `404 Client not found` |

Membership is checked by existence only: `validate_members` does not filter on `tenant_memberships.is_active`, so a
deactivated member of the tenant is accepted. On `PATCH`, `null` skips validation and clears the reference.

The handler-level tests in `backend/tests/test_clients_workspace.py` assert the tenant filters in the SQL of the
group, contact and engagement handlers (see [TESTING.md](TESTING.md)); they use a fake session and were not executed here.

---

## 4. Authorization matrix

| Action | Required as built | Target |
|---|---|---|
| List groups, clients, contacts, engagements (all list and read routes) | Tenant member | `clients.read` |
| Create / update group | `owner`, `admin` or `superuser` (`require_client_admin`) | `clients.manage` |
| Create / update client (including archive via `status`) | `owner`, `admin` or `superuser` | `clients.write`; archive needs `clients.manage` |
| Create / update contact | `owner`, `admin` or `superuser` | `clients.write` |
| Create / update engagement, replace team | `owner`, `admin` or `superuser` | `clients.write` |
| Read engagement billing fields | Tenant member | a billing permission |

The Target codes are proposals. None is seeded (`backend/scripts/seed_permissions.py` contains only `access.*` and
`teams.*`), and the router uses neither `require_permission` (PR-004) nor `require_permission_code` (PR-047). The
strings `clients.read`, `clients.create` and `clients.write` appear only as sample data in
`backend/tests/test_access_rbac_matrix.py`, `backend/tests/test_access_roles_listing.py` and
`backend/tests/test_security_hardening.py`.

Consequences: every member can read every client, contact (with follow-up aggregates) and engagement (with billing
amount) of the tenant; only owners and admins can change anything; the frontend shows write actions to everyone.

---

## 5. Sensitive data and PII

| Data | Location | Sensitivity |
|---|---|---|
| Contact name, designation, email, phone, communication preference | `client_contacts` | Personal data |
| Client email, phone, address | `clients` | Personal data when the client is an individual |
| PAN | `clients.pan` | Tax identifier; personal data for individuals |
| GSTIN | `clients.gstin` | Business tax identifier |
| Free-text notes | `clients.notes`, `client_groups.description` | Treat as confidential |
| Billing basis, amount and status | `client_engagements` | Commercially confidential |
| Last communication time and open document-request count per contact | derived in `GET /client-contacts` | Reveals activity with the contact |

Values are stored in plain columns, returned in full to any member and not masked. No field-level encryption,
masking, export control or retention rule exists. The UI offers CSV export of the clients, groups, contacts and
engagements lists to any member. Search terms travel in query strings; the platform access log omits query strings
(`backend/tests/test_foundation.py::test_each_request_is_logged_once_without_query_string`), but reverse-proxy logs
must be configured likewise.

---

## 6. Audit requirements

Target: every create, update, status change and team change records the actor (from the session, never the body), the
time, the record ID and the changed fields. As built: nothing is recorded — no history table, no `created_by` /
`updated_by`, no audit service (`backend/app/audit/` is a placeholder). This does not meet the platform rule "audit
sensitive changes".

---

## 7. Input validation

| Control | As built |
|---|---|
| Length limits on every string; `progress_percent` 0–100; team ≤ 50 | Yes (Pydantic) |
| UUID parsing of IDs | Yes |
| SQL injection | Bound parameters throughout; search terms are bound `ILIKE` values |
| Wildcards in search | `%` and `_` in `q` are not escaped; they widen the match within the tenant only |
| Email, PAN, GSTIN, PIN formats | Client-side only on Add Client; not on the API |
| Allowed values for statuses, `client_type`, preference | No (normalised, not validated) |
| Mass assignment | Update schemas list fields explicitly; `tenant_id`, `id`, `client_code`, a contact's `client_id` and an engagement's `client_id` cannot be changed |
| Output encoding | React escapes rendered values |

---

## 8. Module-specific rules

1. **A contact is not a user.** `client_contacts` rows carry no credential. Client logins belong to the client portal
   (PR-040) and must stay a separate identity store.
2. **Client codes are not secrets.** They are sequential and guessable; authorization must never rely on a code or ID.
3. **No statutory data here.** Client records must not store CIN, DIN, filings or evidence; those live on entities and
   filing modules with their own immutability rules. An engagement's `financial_year` and `due_date` are firm-side
   planning values, not statutory due dates; statutory dates belong in versioned compliance rules (PR-014).
4. **Hard delete is not exposed** and must stay unexposed until an archive-first policy and audit exist, because the
   schema cascades to contacts, engagements and team rows.

---

## 9. Threats and mitigations

| Threat | Mitigation as built | Residual risk |
|---|---|---|
| Reading another tenant's record by ID | Tenant filter on every lookup; 404 on mismatch | Low; no HTTP-level test |
| Forged `X-Tenant-ID` | Server-side membership check | Low |
| Linking another tenant's group, entity or user | `validate_group`, `validate_engagement_entity`, `validate_members` | Low; inactive members still accepted |
| Ordinary member editing client data | `require_client_admin` | Low; role check is coarse |
| Over-broad read of PII and billing by any member | None | Open |
| Bulk extraction (unbounded lists, CSV export) | None | Open |
| Untraceable change to a client record | None | Open |
| Duplicate client codes under concurrency | Unique constraint; request fails with 500 | Availability only |
| Information leak in error bodies | Generic 500 body with request ID only | Low |

---

## 10. Security gaps

1. Inactive members accepted as staff references (`REQ-CLM-TEN-004`).
2. No audit trail for any write (`REQ-CLM-AUD-001` to `REQ-CLM-AUD-004`).
3. Role-name authorization; no read restriction on PII or billing (`REQ-CLM-SEC-003`, `REQ-CLM-SEC-004`).
4. Unbounded list endpoints (`REQ-CLM-API-009`).
5. No HTTP-level tenant-isolation or authorization test for this router (`REQ-CLM-TEST-003`, `REQ-CLM-TEST-004`).
6. No retention or erasure rule for contact personal data.
7. No permission-aware UI; write controls and CSV export are visible to every member.

The PR-056 audit lists this router once, at INFO level, for its membership-role guard. That audit is a source-level
scan, not evidence that the behaviour above was exercised.
