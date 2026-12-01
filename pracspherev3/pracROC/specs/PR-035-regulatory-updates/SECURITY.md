# PR-035-regulatory-updates — SECURITY.md

## 1. Purpose

This document records the security posture of **PR-035 — Regulatory Updates** in **PracROC** as built on 2026-10-03 and the controls the target spec requires. It stays consistent with the root `SECURITY.md` (platform authentication, tenancy and known gaps) and `docs/security/*`. Nothing was executed.

---

## 2. Authentication

Every route depends on `get_tenant_context`, which depends on `get_current_user` (`backend/app/api/deps.py`): a `Bearer` JWT is decoded with `decode_access_token`, the user is loaded and must be active. Failures return 401 (`Authentication required`, `Invalid access token`, `Invalid user`). No route in this module is public. The frontend attaches the token from `authStore` through the axios interceptor and refreshes once on 401.

---

## 3. Tenant isolation

| Query | Scope as built |
|---|---|
| `get_update_or_404` | `RegulatoryUpdate.id == update_id AND tenant_id == context.tenant.id` |
| `list_regulatory_updates` | `tenant_id == context.tenant.id` plus filters |
| `list_impacts`, `list_history` | Parent verified via `get_update_or_404`, then child filtered by `tenant_id` and `update_id` |
| `create_impact` entity check | `Entity.id == payload.entity_id AND Entity.tenant_id == context.tenant.id`, else 400 `Invalid entity` |
| `list_all_impacts` | `RegulatoryUpdateImpact.tenant_id == context.tenant.id` plus filters (tested in `test_documents_slice_listings.py`) |
| `update_impact` | `RegulatoryUpdateImpact.id == impact_id AND tenant_id == context.tenant.id` |

Writes set `tenant_id = context.tenant.id`; no create schema accepts `tenant_id`. Cross-tenant ids therefore produce 404 (updates, impacts) or 400 (entity). `update_impact` does not re-load the parent update, but the impact's own `tenant_id` filter is sufficient because both are written from the same context.

Database level: `tenant_id` NOT NULL + FK CASCADE + index on all three tables; no row-level security.

---

## 4. Authorization matrix

| Action | Required as built | Target |
|---|---|---|
| List / read updates, impacts, history, impact register | Active tenant membership (any role) or superuser | `regulatory_updates.read` (Planned) |
| Create update | `membership_role` in `{owner, admin, superuser}` (`require_admin`) | `regulatory_updates.manage` (Planned) |
| Patch update (including acknowledgement, implementation, status) | `require_admin` | `regulatory_updates.manage`; acknowledgement by a user other than the creator (maker-checker, Planned) |
| Create / patch impact | `require_admin` | `regulatory_updates.manage` |
| Create history event | `require_admin` | `regulatory_updates.manage` |
| Delete anything | No route | Keep no DELETE; archive via `status` |

`require_admin` is a local function in the router; it does not consult `backend/app/core/permissions.py` or `backend/app/core/rbac.py`, and no permission code for this module exists in `backend/scripts/seed_permissions.py`. The role set matches most other module routers (PR-056 INFO `AUTHORIZATION` finding for this file). A superuser acting on a tenant without membership passes with `membership_role="superuser"`.

---

## 5. Sensitive data and PII

- The tables hold regulatory text and references, not personal data. `owner_reference` (impact) and `notes`/`summary` are free text and may be used to type a person's name or client details; they are stored in clear and returned to any tenant member.
- `source_url_reference` is a client-supplied string. It is not validated as `http(s)` and is not rendered as a link today; when a link is added the UI must reject `javascript:` and non-HTTP schemes and use `rel="noopener noreferrer"`.
- No secrets, tokens, DSC material or files are stored by this module.

---

## 6. Audit requirements

| Event | As built | Target |
|---|---|---|
| Update created | `regulatory_update_history` row `REGULATORY_UPDATE_CREATED` | + actor, + central audit event |
| `status` changed | `STATUS_CHANGED` row with from/to | + actor |
| Acknowledgement / implementation status changed | Not recorded | History row with actor and timestamp |
| Other update fields changed | Not recorded | Field-level diff in history or central audit |
| Impact created / changed | Not recorded | History row on parent update with actor |
| Manual history event | Stored as supplied | Actor taken from session, not body |

There is no actor column anywhere in the module. The root `SECURITY.md` rule that "actor fields are taken from the authenticated session; values supplied in a request body are ignored" is satisfied trivially because no actor field exists, but it also means nobody is recorded.

---

## 7. Input validation

- Pydantic enforces required fields, length limits and types (UUID, date, datetime, bool). Unknown body keys are ignored (default `extra="ignore"`).
- Strings used in filters are compared with `==` after `.upper()` or via `ILIKE` with the SQLAlchemy parameter binding; there is no raw SQL, so no SQL injection path. The `q` term is wrapped in `%…%` without escaping `%`/`_`, so a user can widen but not break the search.
- Classification values are not restricted to a vocabulary; see `SPEC.md` section 5.3.
- Statutory values entered here (dates, form codes, circular numbers) are user-supplied and must be re-verified against the MCA notification before any compliance rule or form definition is changed; this module does not and must not write those tables.

---

## 8. Module-specific rules

- **No automatic effect on compliance data.** An update or impact must never change `compliance_rules`, `mca_form_versions` or filing records directly; it only informs a human who then versions a rule or form through PR-014 / PR-017 with their own review step.
- **Human review of ingested or AI-summarised updates.** When PR-033 adapters or PR-044 AI produce candidate updates, they must land in a reviewable state (proposed `status=DRAFT`, `acknowledgement_status=UNACKNOWLEDGED`) and be promoted only by an authorised user.
- **History immutability.** No API path updates or deletes history rows; keep it so and consider revoking `UPDATE`/`DELETE` on `regulatory_update_history` for the application role.
- **Read exposure.** Any tenant member can read all updates and impacts, including internal notes about specific client entities. If that is not acceptable, introduce `regulatory_updates.read` and restrict members by team (PR-047 scopes).

---

## 9. Threats and mitigations

| Threat | Mitigation as built | Residual |
|---|---|---|
| Cross-tenant read of an update | `tenant_id` filter on every query → 404 | None known |
| Linking an impact to another tenant's entity | Entity lookup scoped to tenant → 400 | None |
| Member escalates to create/patch | `require_admin` role check | Role set is coarse; no fine-grained permission |
| Forged actor on manual history | No actor field | Nobody is recorded — accountability gap |
| Enumeration / scraping | Bearer + membership required | Lists are unbounded; large tenants can pull all rows in one call (PR-057 MEDIUM) |
| Denial of service via large `q` or many filters | Pydantic types only | No length cap on `q`; no rate limit beyond login throttles |
| Stored XSS via `summary`, `notes`, `title` | React escapes text; `whiteSpace: pre-wrap` keeps it text | Safe unless rendered with `dangerouslySetInnerHTML` later |
| Malicious `source_url_reference` | Not rendered as a link | Validate scheme before linking |
| Status spoofing (`acknowledgement_status=ACKNOWLEDGED` on create by the same user) | None | Maker-checker Planned |

---

## 10. Security gaps

1. No permission codes; coarse owner/admin role check for mutations; reads open to every member.
2. No actor on history; acknowledgement and implementation changes unlogged; no central audit event.
3. Unbounded list queries (two PR-057 MEDIUM findings).
4. No maker-checker separation between creating and acknowledging an update.
5. `source_url_reference` and free-text vocabularies unvalidated.
6. No tenant-isolation or authorization test at HTTP level for this module.
