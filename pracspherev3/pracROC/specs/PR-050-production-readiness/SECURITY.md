# PR-050-production-readiness — SECURITY.md

## 1. Purpose

Security posture of the production-readiness module as built on 2026-10-03 and the controls the
target spec requires. Platform-level behaviour (JWT handling, throttling, security headers, CORS,
configuration guards) is documented in root `SECURITY.md` and `specs/PR-002-authentication/`; this
file covers only what this module adds or relies on.

---

## 2. Authentication

Every route depends on `get_tenant_context`, which depends on `get_current_user`
(`backend/app/api/deps.py`): a Bearer JWT is mandatory; missing or invalid → 401 with the standard
error body. No route is public. The frontend sends the token from `authStore` through the shared
axios client and retries once after refresh.

---

## 3. Tenant isolation

| Query | Scoping |
|---|---|
| `list_assessments` | `ProductionReadinessAssessment.tenant_id == context.tenant.id` |
| `get_assessment_or_404` | `id == assessment_id AND tenant_id == tenant_id` |
| `list_checks` / `list_blockers` / `list_evidence` | parent resolved in tenant first; then `<Child>.tenant_id == context.tenant.id AND assessment_id == assessment_id` |
| `create_*` | parent resolved in tenant first; `tenant_id=context.tenant.id` set server-side |
| `list_history` | `ProductionReadinessHistory.tenant_id == context.tenant.id` |

`tenant_id` is never read from a request body or query string. Cross-tenant reference validation:
`assessment_id` is validated against the tenant; `evidence_reference`, `linked_check_reference`,
`remediation_reference`, `waiver_reference` and all `*_reference` columns are free text and are not
validated against any table, so they cannot leak data but can dangle.
`backend/tests/test_production_readiness_tenant_isolation.py` asserts the five filter expressions
exist in the router source (static check, not a request-level test).

---

## 4. Authorization matrix

| Action | Required as built | Target |
|---|---|---|
| List / read assessments, checks, blockers, evidence, history | tenant membership (any role) or superuser | `production_readiness.read` (Planned) |
| Create assessment | `membership_role` in `{owner, admin, superuser}` (`require_admin`) | `production_readiness.manage` (Planned) |
| Update assessment (incl. setting `APPROVED`, `approver_reference`, `approved_at`) | owner / admin / superuser | `production_readiness.approve`; approver ≠ owner; server sets approver from session (Planned) |
| Create check / blocker / evidence | owner / admin / superuser | `production_readiness.manage` (Planned) |
| Update / resolve / waive check or blocker | no route | `production_readiness.manage` with history + actor (Planned) |
| Delete anything | no route | none planned; records are permanent |

`require_admin` is a local function; the PR-047 catalog (`backend/app/core/rbac.py`) is not
consulted, so custom roles granted readiness permissions would still be refused and an `admin`
cannot be restricted.

---

## 5. Sensitive data and PII

- The tables hold operational metadata: release identifiers, environment names, free-text
  references (names or e-mail addresses of owners, reviewers, approvers, operators) and evidence
  locations (`reference`, e.g. storage URIs). No credentials, tokens or document contents are stored.
- `reference` and `metadata_json` are free text; operators must not paste secrets (connection
  strings, pre-signed URLs) into them. No redaction exists (Planned: reject values matching
  secret patterns, or document the rule in the runbook).
- Owner / approver references are personal data under the tenant's control; retention follows the
  tenant lifecycle (`ON DELETE CASCADE` from `tenants`).

---

## 6. Audit requirements

| Event | As built | Target |
|---|---|---|
| Assessment created | history `ASSESSMENT_CREATED` (no actor) | history + `SecurityAuditEvent` with actor, request id |
| Assessment status changed | history `ASSESSMENT_STATUS_CHANGED` from / to (no actor) | same plus actor; approval events distinguishable |
| Assessment fields changed without status change | nothing | history `ASSESSMENT_UPDATED` with changed keys in `details_json` |
| Check / blocker / evidence created | nothing | history per child with actor |
| Reads | platform access log only (`X-Request-ID`) | unchanged |

The actor is available on `context.user` and `context.membership` but is not written.

---

## 7. Input validation

Pydantic enforces lengths and the 0–100 score range; UUID path parameters are typed. Status-like
fields are uppercased and otherwise unrestricted; `metadata_json` is not parsed. Search `q` is
passed to `ilike` through a bound parameter (no SQL injection); `%` and `_` inside `q` act as
wildcards (accepted behaviour). No request size limit beyond platform defaults.

---

## 8. Module-specific rules

### 8.1 Evidence immutability

Platform rule 6 (never overwrite filing evidence) applies to readiness evidence by analogy. As built
the API has no update or delete route for `production_readiness_evidence`, so rows are append-only
at the API boundary. The database does not enforce it (`updated_at` column, no trigger / grant).
Target: revoke `UPDATE` / `DELETE` for the application role on evidence and history tables or add a
`BEFORE UPDATE OR DELETE` trigger that raises (Planned, via migration).

### 8.2 Checksums and provenance

`checksum_reference`, `captured_by_reference`, `captured_at` exist and are asserted by
`test_recent_readiness_backup_fields.py`. They are optional; the runbook
`docs/runbooks/BACKUP_RESTORE.md` asks for checksum "if available". Target: require
`checksum_reference` for `BACKUP` and `RESTORE_TEST` evidence (Planned).

### 8.3 Maker-checker

`owner_reference`, `reviewer_reference`, `approver_reference` are stored but any admin may set all
three and set `status = APPROVED` in one PATCH. Platform rule 10 is not met (Planned: `/approve`
action, approver from session, approver ≠ owner).

### 8.4 No automation

The module never calls deployment, backup or infrastructure APIs; an attacker with admin rights can
falsify readiness records but cannot trigger operations through this module.

---

## 9. Threats and mitigations

| Threat | Mitigation as built | Gap |
|---|---|---|
| Cross-tenant read of readiness records | tenant filter on every query; parent-in-tenant check | no request-level test |
| Privilege escalation by `member` to create / approve | `require_admin` on all writes | permission codes absent |
| Falsified approval (self-approval) | none | maker-checker Planned |
| Tampered evidence | no update / delete route | DB-level immutability Planned |
| Secrets in evidence references | none | guidance / pattern check Planned |
| Enumeration of assessment ids | UUID v4 ids; 404 for other tenants | — |
| Unbounded list responses (DoS by volume) | history capped at 500 | assessments / children unbounded; pagination Planned |

---

## 10. Security gaps (summary)

1. No permission codes; role names hard-coded in `require_admin`.
2. Approver / actor fields client-supplied; no maker-checker.
3. History lacks actor and request id; no `SecurityAuditEvent`.
4. Evidence / history immutability not enforced in the database.
5. No request-level authorization or cross-tenant tests.
6. Unbounded list sizes on four routes.
