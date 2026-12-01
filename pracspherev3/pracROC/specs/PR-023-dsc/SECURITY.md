# PR-023-dsc — SECURITY.md

## 1. Purpose

This document states the security rules of the DSC module, how the code meets them today, and where it does not.
A Digital Signature Certificate lets its holder sign statutory filings with legal effect, so the module carries
one absolute rule: PracROC records facts **about** a certificate and never holds the means to sign with it.

It complements the platform document [SECURITY.md](../../SECURITY.md) and must stay consistent with it.

---

## 2. Authentication

- Every route in `backend/app/api/v1/dsc.py` depends on `get_tenant_context`, which depends on `get_current_user`
  (`backend/app/api/deps.py`). A request without a valid `Authorization: Bearer` access token receives `401`.
- There is no anonymous, API-key or portal-user access path to DSC data.
- The frontend attaches the token and `X-Tenant-ID` through the shared axios client `frontend/src/api/client.ts`;
  screens are reachable only inside `ProtectedRoute`.

---

## 3. Tenant Isolation

| Query / operation | How it is scoped |
| --- | --- |
| `get_dsc_or_404` | `DscCertificate.id == dsc_id AND DscCertificate.tenant_id == tenant_id` — another tenant's ID returns `404`, not `403` |
| `list_dsc` | `DscCertificate.tenant_id == context.tenant.id` before any filter |
| `list_all_dsc_entity_links` | `DscEntityLink.tenant_id == context.tenant.id` |
| `list_dsc_usage` | `DscUsageLog.tenant_id == context.tenant.id`; the optional `dsc_id` / `entity_id` filters are additional |
| `list_dsc_entities`, `list_dsc_history` | parent checked with `get_dsc_or_404`, then child filtered by `tenant_id` and `dsc_id` |
| `create_dsc`, `create_dsc_entity_link`, `create_dsc_history`, `create_dsc_usage` | `tenant_id` is taken from the context, never from the body; no schema has a `tenant_id` field |
| Cross-tenant references | `entity_id` (link and usage) and `filing_id` (usage) are looked up with the caller's `tenant_id`; a foreign ID gives `400` |
| Entity overview (`backend/app/api/v1/entities.py`) | joins links to certificates with both sides filtered by `tenant_id` |

`tenant_id` comes from the `X-Tenant-ID` header after membership is verified server-side
(`backend/app/core/tenancy.py`). A superuser bypasses the membership check. `holder_reference_id` and
`related_reference_id` are free text and are not validated against any tenant-owned record.

Static audit evidence: `docs/audits/pr052-enterprise-audit.json` (8 routes for `dsc.py`) and
`pr054-api-contract-validation.json` (the eight original handlers) record `tenant_context: true` and
`tenant_filter: true`; both reports were generated on 2026-10-02. The three routes added later
(`list_all_dsc_entity_links`, `list_dsc_usage`, `create_dsc_usage`) are not in those reports and are covered only
by this review and, for the usage list and append, by the handler tests in `backend/tests/test_mca_slice_endpoints.py`.

---

## 4. Authorization Matrix

| Action | Route | Required as built | Target |
| --- | --- | --- | --- |
| List / read certificates | `GET /dsc`, `GET /dsc/{dsc_id}` | Any tenant member | Permission `dsc.read` (proposed); PAN masked without `dsc.read_sensitive` (proposed) |
| List links | `GET /dsc/entity-links`, `GET /dsc/{dsc_id}/entities` | Any tenant member | `dsc.read` |
| List history | `GET /dsc/{dsc_id}/history` | Any tenant member | `dsc.read` |
| List usage | `GET /dsc/usage` | Any tenant member | `dsc.usage.read` (proposed) |
| Create certificate | `POST /dsc` | owner / admin / superuser | `dsc.manage` (proposed) |
| Update certificate, change status | `PATCH /dsc/{dsc_id}` | owner / admin / superuser | `dsc.manage`; revoke / suspend under maker-checker |
| Assign to entity | `POST /dsc/{dsc_id}/entities` | owner / admin / superuser | `dsc.assign` (proposed) |
| Record usage | `POST /dsc/{dsc_id}/usage` | owner / admin / superuser | Written by the filing flow for the acting preparer; `dsc.usage.record` (proposed) for manual entries |
| Post manual history | `POST /dsc/{dsc_id}/history` | owner / admin / superuser | Restricted to note-type events; system event types reserved |

As built, authorization is the module-local `require_admin(context)` comparing `membership_role` with
`{"owner", "admin", "superuser"}`. No permission code for DSC exists in `backend/app/core/permissions.py`,
`backend/app/core/rbac.py` or the seed script, and `frontend/src/app/permissions.ts` is a placeholder, so the UI
cannot hide actions by permission: Add DSC and Assign Entity are shown to every member, and a non-admin who submits
gets `403` from the API. The PR-056 report lists this file under `INFO - AUTHORIZATION`
("Privileged membership-role bypass/guard present; confirm this is intentional").

---

## 5. Sensitive Data and PII

| Data | Sensitivity | As built |
| --- | --- | --- |
| `pan` | Personal identifier | Stored in clear text; returned unmasked to every tenant member; searchable by substring |
| `din` | Public identifier of a director, still personal | Stored and returned in clear text |
| `holder_name`, `custodian_name`, `used_by_name` | Personal data | Clear text |
| `certificate_serial_number`, `token_serial_number` | Identifiers that help target a certificate or token | Clear text; not secrets |
| `storage_location` | Reveals where a signing token is physically kept | Visible to every tenant member |
| `notes`, `failure_reason`, `purpose` | Free text | No content control |

The Register and Usage History screens export CSV files in the browser (`downloadCsv`, `frontend/src/utils/csv.ts`)
that include PAN, DIN, custodian, storage location, user names and audit references. Any member who can load the
page can export; the export is not logged.

Target: PAN masked in list responses, column-level protection decided with the platform encryption design
([docs/security/encryption.md](../../docs/security/encryption.md)), and `storage_location` limited to roles that
manage custody.

---

## 6. DSC Secrets Rule

**PracROC must never accept, store, log, export or display a private key, a certificate container (PFX / P12),
a token PIN, a token password, a PUK or any recovery secret.**

Verification performed in this review (static):

- `backend/app/models/dsc_certificate.py`, `dsc_entity_link.py`, `dsc_history.py`, `dsc_usage_log.py` and the
  migrations `0023_dsc.py` / `0052_mca_filing_dsc_ext.py` contain no column whose name or type holds such a value.
  `token_name`, `token_serial_number` and `device_reference` identify hardware; `custodian_name` and
  `storage_location` describe custody.
- `backend/app/schemas/dsc.py` has no field for a secret, and no route accepts a file upload.
- `frontend/src/api/dsc.ts` types and the `AddDscModal` / `AssignDscModal` forms in
  `frontend/src/pages/dsc/components/dscShared.tsx` have no PIN, password or key field.
- No DSC code performs signing, opens a token or calls a cryptographic library.

Residual risk as built:

1. Unknown JSON fields are silently dropped rather than rejected (schemas do not set `extra="forbid"`), so a
   client that wrongly sends a `pin` field gets `201` instead of an error. The value is not stored.
2. Free-text fields (`notes`, `failure_reason`, `purpose`, `device_reference`) accept anything. A user can type a
   PIN there; nothing detects it.
3. The UI carries no warning text telling users not to record PINs or passwords.

Target (`Planned`): schemas forbid extra fields; a server-side guard rejects free text that matches secret-like
labels ("PIN", "password", "passphrase" followed by a value); the create / edit forms display a standing notice;
request logging never includes DSC request bodies.

---

## 7. Audit Requirements

| Requirement | As built |
| --- | --- |
| Creation recorded | Yes — `DSC_CREATED` |
| Status change recorded with before / after | Yes — `STATUS_CHANGED` |
| Renewal / expiry-date change recorded | Yes — `RENEWAL_UPDATED` |
| Usage recorded with user, time and result | Yes when the usage route is called — `dsc_usage_logs` plus `DSC_USED`; `used_by_user_id` is taken from the session |
| Assignment to an entity recorded | No |
| Custodian / location / token edits recorded | No |
| Actor on history rows | No — `dsc_history` has no user column |
| History and usage immutable | By API only (no update / delete route); not enforced by the database |
| Central audit log entry | No — `backend/app/audit/*` are placeholders |

`used_by_name` and `audit_reference` on a usage row are caller-supplied text; the authoritative actor is
`used_by_user_id`. This is in line with the known gap on free-text reference fields in the root `SECURITY.md`.
`POST /dsc/{dsc_id}/history` lets an administrator insert a row with any `event_type`, including the system
values, so history rows cannot yet be treated as tamper-evident.

---

## 8. Input Validation

- Path IDs and reference IDs are typed `UUID`; malformed values give `422`.
- String lengths are bounded by the Pydantic schemas to the column sizes; `notes` and `failure_reason` are unbounded `Text`.
- Search terms are passed as bound parameters to `ILIKE`; `%` and `_` typed by the user act as wildcards (no escaping).
- No format validation for DIN or PAN, no date-order check, no vocabulary check for status-like fields.
- Validation errors never echo the submitted value (`validation_exception_handler` strips `input`).

---

## 9. Threats and Mitigations

| Threat | Mitigation as built | Gap |
| --- | --- | --- |
| Cross-tenant read or write of DSC records | Tenant filter on every query; `404` for foreign IDs | No DSC-specific API-level isolation test |
| Member without need-to-know reads PAN, custodian and storage location | None | Permission codes and masking |
| Secret captured in the system | No column, field or upload accepts one | Free-text guard, `extra="forbid"`, UI notice |
| Expired or revoked DSC believed valid | Screens derive "Expiring Soon" / "Expired" from `valid_to` in the browser; stored `status` is manual | Server-side derivation with a configurable window, alerts, usage refusal |
| Fabricated or silently altered history | No update / delete routes | Actor column, reserved event types, database-level immutability, central audit |
| Usage recorded against the wrong certificate or entity | Tenant validation of `entity_id` / `filing_id` | Assignment and status checks; usage written by the filing flow |
| Bulk extraction through unbounded lists and CSV export | None | Pagination, export permission, export audit |
| Misuse of a token by its custodian | Custodian and location are recorded | Custody hand-over log and periodic attestation |

---

## 10. Security Gaps

1. No granular permission; reads are open to every tenant member.
2. PAN unmasked and unencrypted.
3. No guard or notice against secrets in free text; extra fields ignored rather than rejected.
4. History has no actor and accepts arbitrary administrator-posted events.
5. Assignment and custody changes are not audited.
6. No maker-checker on revoke, suspend or assignment.
7. No rate limiting or pagination on list routes; unrestricted client-side CSV export including PAN.
8. No DSC-specific authorization or tenant-isolation test at HTTP level (see [TESTING.md](TESTING.md)).

Related: [docs/security/security-model.md](../../docs/security/security-model.md),
[docs/security/authorization.md](../../docs/security/authorization.md),
[docs/security/audit-logging.md](../../docs/security/audit-logging.md),
[docs/architecture/multi-tenancy.md](../../docs/architecture/multi-tenancy.md).
