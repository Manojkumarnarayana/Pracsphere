# PR-066-incorporation-data-gaps — SECURITY.md

## 1. Purpose

Authentication, tenant isolation, authorization and sensitive data for PR-066.

---

## 2. Built (items 8 and 2)

| Concern | Behaviour |
| --- | --- |
| Authentication | Unchanged: every endpoint requires a signed-in user and an active tenant membership |
| Authorization | `PATCH /entities/{id}` requires entity admin (`require_entity_admin`); the profile PUT and the review POST require owner / admin / superuser (`require_company_admin`) |
| Tenant isolation | The profile copy is loaded by the entity's `tenant_id` and `id`; migration 0069 joins on both `entity_id` and `tenant_id` |
| Audit | Every changed classification value appends a `company_master_history` row, including values copied by migration 0069 |
| Sensitive data | None: category, class, sub-category and listing status are public MCA classification. Redirects carry record ids only |

---

## 3. Built (item 1)

| Concern | Behaviour |
| --- | --- |
| Authorization | `PUT .../offices/{type}`, `PATCH` and `POST .../addresses` require entity admin (`require_entity_admin`); a member gets 403 |
| Tenant isolation | The entity is loaded by tenant; the PATCH loads the address by id, entity and tenant (another tenant's address is 404); office-history rows are written with the entity's tenant |
| Audit | Every change of a current office appends `company_master_history` (actor, old and new address, effective date, form, SRN) and an office-history period; history rows are never updated except closing `effective_to` |
| Sensitive data | Company office addresses are public MCA data; tests use synthetic addresses only |

## 4. Built (item 3)

| Concern | Behaviour |
| --- | --- |
| Authorization | `GET /company-reference/*` needs a tenant session only (read-only reference data); `POST /entities` keeps `require_entity_admin` |
| Tenant isolation | Reference data is not tenant data. The office and profile created by `POST /entities` use the new entity's tenant. Migration 0071 writes history and audit rows with each row's own tenant |
| Audit | Every ROC value changed by migration 0071 has a `company_master_history` or `security_audit_events` row with the old value; the registered office saved by Add Entity writes history and an office period |
| Sensitive data | None: CIN, ROC and office are public MCA data. Tests use synthetic CINs |

## 5. Built (item 7)

| Concern | Behaviour |
| --- | --- |
| Authorization | `GET /mca/form-catalogue` needs a tenant session only (read-only); `POST /documents/upload` keeps its document-admin check for each file |
| Tenant isolation | The catalogue reads `mca_form_definitions` of the active tenant only (tested); repository files are not tenant data |
| Sensitive data | None; form codes and names are public. Tests use synthetic file names |

## 6. Built (item 5)

| Concern | Behaviour |
| --- | --- |
| Authorization | `GET .../person-link` and the overview need a tenant session; `PUT` / `DELETE .../person-link` need owner / admin (tested) |
| Tenant isolation | Candidates, links and open issues are read within the caller's tenant; a link target from another tenant is 400; the unique index is per tenant |
| Sensitive data | PANs are compared, never logged: link audit rows and the 0072 log carry ids and names only. Tests use synthetic PANs |
| Integrity | Automatic links need PAN and normalised name; differing names need an explicit user action; contradicting PANs are refused |

## 7. Built (item 4)

| Area | As built |
| --- | --- |
| Authorization | `POST /share-capital/{id}/subscribers-allotment` (also a preview) and `PATCH /shareholders/{id}/memberships/{id}` need owner / admin (tested 403); `GET .../subscribers-allotment` needs a tenant session |
| Tenant isolation | Profile, entity, classes, people, memberships, holdings and masters are read within the caller's tenant; a `shareholder_id` of another tenant is "shareholder not found" |
| Integrity | One transaction: any problem refuses the whole call before writing; idempotent per subscriber and class; distinctive numbers never reuse a number already on the class; existing folios and distinctive numbers are kept |
| Audit | Membership PATCH writes `SHAREHOLDER_MEMBERSHIP_UPDATED` (before / after); numbering master changes write `COMPANY_MASTER_RECORD_*`; `share_capital_history` and `statutory_register_history` record the allotment. Error messages never print a PAN. Tests use synthetic PANs |

## 8. Built (item 6)

| Area | Control |
| --- | --- |
| Authorization | Create, decide, target and apply need owner / admin (tested 403); reads need a tenant session |
| Tenant isolation | Documents, entity, client, job and fields are loaded within the caller's tenant; stored files are read only under the tenant's storage prefix |
| PII | Excerpts, the witness text, history notes and allotment errors go through `app/core/pii.redact_text`; history rows hold field keys and counts, never values. Extracted PANs are shown in the review (as on the director and shareholder pages). No date of birth is read; the DIN letter's address block is ignored |
| Integrity | One transaction; refused while a differing value is undecided; duplicate guard on create and on identity changes; DIN uniqueness rule of the directors API; idempotent re-runs |
| Repository | Client PDFs, their text, PAN, DIN and addresses never enter the repository: the parsers were designed from a masked view and tests use synthetic PDFs |

## Related

[SPEC.md](SPEC.md)

_Last reviewed: 2026-10-27._
