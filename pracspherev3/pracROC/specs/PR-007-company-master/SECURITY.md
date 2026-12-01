# PR-007-company-master — SECURITY.md

## 1. Purpose

This document states the security behaviour of the Company Master module as built, the target behaviour, and the gaps between them. It is consistent with the root [SECURITY.md](../../SECURITY.md), which describes platform-wide authentication, tenancy and HTTP hardening. It was produced by reading the source; no security test was run.

---

## 2. Authentication

- Every route depends on `get_tenant_context`, which depends on `get_current_user` (`backend/app/api/deps.py`). A request without a valid `Authorization: Bearer` access token is refused with 401 before any company-master code runs.
- Deactivated users are refused (`Invalid user`).
- The module defines no public or unauthenticated route and performs no outbound call. No external MCA request is made in this batch.

---

## 3. Tenant isolation

| Step | Mechanism |
|---|---|
| Tenant resolution | `X-Tenant-ID` header → `get_tenant_context` verifies the tenant is active and that the caller has a membership (a superuser bypasses membership) |
| Entity resolution | `get_company_entity()` selects `Entity` with `Entity.id == entity_id` and `Entity.tenant_id == tenant_id`; an entity of another tenant yields the same 404 as a missing one |
| Child-row reads | every `select()` on the five tables, and on `entity_addresses` in the comparison, filters on `tenant_id == context.tenant.id` and `entity_id` |
| Child-row writes | new rows set `tenant_id=context.tenant.id`; no schema accepts `tenant_id` or `entity_id` in the body |

Cross-tenant reference validation: the only reference a caller supplies is `entity_id` in the path, and it is validated against the tenant on every route. Review decisions name registry field keys, not ids. `related_srn` and `related_form` are free text and reference nothing.

Residual risk: the database has no constraint binding a child row's `tenant_id` to its entity's tenant, and no row-level security. Isolation depends on every future code path calling `get_company_entity()` or filtering on `tenant_id`.

---

## 4. Authorization matrix

| Action | Route | As built | Target |
|---|---|---|---|
| View company profile | GET `…/company-profile` | any tenant member | permission to read entity master data, scoped to the entities the member may see |
| Save company profile | PUT `…/company-profile` | `require_company_admin`: role `owner`, `admin` or `superuser` | edit permission; maker-checker approval |
| View office history | GET `…/company-office-history` | any tenant member | read permission |
| Add office-history entry | POST `…/company-office-history` | `require_company_admin` | edit permission; entry linked to the filing that effected the change |
| View capital profile | GET `…/company-capital-profile` | any tenant member | read permission |
| Save capital profile | PUT `…/company-capital-profile` | `require_company_admin` | derived from approved share-capital transactions (PR-027) |
| View MCA sync state | GET `…/mca-sync-state` | any tenant member | read permission; raw snapshot restricted |
| Save MCA sync state | PUT `…/mca-sync-state` | `require_company_admin` | integration layer only; not a user action |
| View comparison | GET `…/company-master-comparison` | any tenant member | read permission |
| Decide a difference | POST `…/company-master-review` | `require_company_admin` | reviewer permission; `ACCEPT_MCA` on critical fields approved by a second person |
| View change history | GET `…/company-master-history` | any tenant member | read permission |

Neither `require_permission` (PR-004) nor `require_permission_code` (PR-047) is used, and `backend/scripts/seed_permissions.py` seeds no entity or company-master permission code. Client-, entity- or team-level scoping does not exist: a member of the tenant can read the company master of every company in the tenant. The same administrator can edit a value and then accept or keep an MCA value for it.

---

## 5. Sensitive data

| Data | Sensitivity | Handling as built |
|---|---|---|
| CIN, registered office, capital, classification | public-registry data, but the internal working copy is client-confidential | readable by any tenant member |
| PAN, TAN, GSTIN, email, phone (on `entities`, PR-006) | tax identifiers and contact data | returned unmasked by the comparison route and shown on both pages; old and new values are copied into history rows |
| `raw_snapshot_json` | undefined content; could contain director or member particulars | returned in full by `GET …/mca-sync-state` to any member; stored as plain text |
| `last_error` | may contain technical detail from an integration | returned to any member |
| History `actor_name`, `notes` | staff names and reviewer comments | returned to any member |
| Bank details | planned; highly sensitive | not stored |

The five tables hold no passwords, tokens or DSC material. No field is encrypted at column level and none is masked in responses.

---

## 6. Audit requirements

Target: every create and update of a company profile, capital profile, office-history entry and sync state, and every reviewer decision, writes an audit record with tenant, entity, actor, time, request ID, old values and new values.

As built: profile and capital edits and review decisions append `company_master_history` rows with actor id and name taken from the session (consistent with the root SECURITY.md rule that actor fields come from the authenticated session), time, old, new and MCA values, and notes. Missing: request ID, a central audit service (`backend/app/audit/*` are placeholders), and any record of sync-state writes or office-history inserts. History rows are never updated or deleted by the API but are removed by cascade when the entity is deleted.

---

## 7. Input validation

- Path `entity_id` and header `X-Tenant-ID` must parse as UUIDs; `limit` on the history route is bounded to 1–200.
- Bodies are validated by Pydantic: maximum lengths on every bounded string, minimum lengths on required address fields, type checks on booleans, dates, datetimes and decimals; review decisions restricted to three literals and 1–100 items.
- All database access uses SQLAlchemy expressions with bound parameters; no SQL is built from strings.
- Not validated: `raw_snapshot_json` (any text of any size), `last_error` (any size), status and classification vocabularies, sign and consistency of capital amounts, date order, identifier formats of accepted MCA values (only re-cased).
- The frontend renders values as React text nodes, so stored text is not interpreted as markup.

---

## 8. Module-specific rules

1. **MCA data never overwrites internal data automatically.** Holds as built: the only path that copies a snapshot value into `entities` or `company_profiles` is an explicit `ACCEPT_MCA` decision by an administrator, and it is recorded in history. Address fields cannot be accepted.
2. **Provenance of MCA data.** Target: the snapshot, its source and its retrieval time are written by the integration adapter and are immutable. As built an administrator can submit any `sync_status`, `last_synced_at`, `last_source` and snapshot, so a `SYNCED` state proves nothing about the registry, and an administrator could write a snapshot and then accept it.
3. **Snapshot retention.** A snapshot is evidence of the registry position at a time. As built each PUT overwrites the single stored snapshot; the history row of a decision keeps only the field's `mca_value`.
4. **AI-derived data.** No AI path exists in this module. When extraction (PR-041) proposes master data, it must enter through a human-reviewed step and never write these tables directly.
5. **Statutory history.** Registered-office and master history must not be deletable by ordinary users. As built the API has no delete route, but deleting the entity cascades.

---

## 9. Threats and mitigations

| Threat | Mitigation as built | Gap |
|---|---|---|
| Reading another tenant's company master by guessing an entity id | tenant-filtered entity lookup returns 404 | covered only by handler tests with a fake session, not HTTP tests |
| Writing into another tenant by supplying its id in the body | schemas carry no `tenant_id` or `entity_id` | — |
| Unprivileged member altering statutory data | role check on all five mutating routes | coarse role, no permission code, no second approver |
| Administrator silently changing master data | field-level history rows with session actor | no central audit; sync-state changes untracked |
| Forged "synced with MCA" state and self-accepted values | none | sync state is client-writable; no maker-checker on `ACCEPT_MCA` |
| Oversized or malformed snapshot | invalid or non-object JSON treated as empty | no size limit |
| Tax identifiers exposed to all staff | tenant membership required | no field-level restriction or masking |
| Loss of statutory history on entity deletion | none | `ON DELETE CASCADE` |
| Injection through free-text fields | bound parameters; React escaping | — |
| Enumeration of entity ids | uniform 404 for missing and foreign entities | on mutating routes the role check precedes the lookup, which reveals nothing about existence |

---

## 10. Security gaps

1. Role-based check only; no permission codes, no entity-level scoping, no maker-checker for edits or `ACCEPT_MCA`.
2. `PUT …/mca-sync-state` lets a user assert a sync result and store an arbitrary snapshot, with no history.
3. `raw_snapshot_json` and `last_error` are unbounded and returned to every member.
4. PAN, TAN and GSTIN are displayed and returned unmasked to all members and duplicated into history.
5. History is module-local, has no request ID, and is lost on entity deletion.
6. No HTTP-level test covers authentication, tenant isolation or authorization for these routes.
7. Tenant consistency between child rows and their entity is not enforced by the database.
8. The UI shows edit and review controls to members who will receive 403.

The PR-056 audit report (`docs/audits/pr056-security-auth-hardening.md`) records one informational `AUTHORIZATION` finding for `backend/app/api/v1/company_master.py` (the role guard, to be confirmed as intentional). An audit report is evidence of source-level review, not proof of production readiness.
