# PR-023-dsc — SPEC.md

## 1. Specification

| Field | Value |
| --- | --- |
| ID | PR-023-dsc |
| Name | DSC Management |
| Product | PracROC |
| Status | Partially built (see [README.md](README.md) "Status") |
| Priority | High — every MCA filing depends on a valid, correctly assigned DSC |
| Type | Feature batch (domain module) |
| Dependencies | PR-001, PR-002, PR-003, PR-006, PR-021 (usage links), PR-022 (migration chain) |

---

## 2. Purpose

PracROC must track the Digital Signature Certificates used for MCA filings so that a practice can answer, at any
time: which certificates exist, whose they are, which entities they can sign for, who physically holds each
token, when each one expires, and when and for what each one was used.

A DSC record may belong to a director, a KMP, an authorised signatory, a practising professional or another
filing signatory.

PracROC tracks metadata only. It never stores the certificate, its private key, the token PIN or any password,
and it does not sign. Actual desktop signing / token integration is a later, separate capability.

---

## 3. Objectives

1. Maintain a tenant-scoped inventory of certificates with holder, identifiers, serial number, class, certifying
   authority, token label, issue and validity dates.
2. Record custody: custodian and storage location of each token.
3. Record assignment of each certificate to the entities it signs for, with the signatory role.
4. Track status and renewal state, and surface certificates that are expiring or expired.
5. Keep an activity history and an append-only usage log linked to filings.
6. Alert before expiry so that filings are not blocked by a lapsed certificate.
7. Present the above in the DSC Dashboard, DSC Register, DSC Usage History and DSC Details screens.

---

## 4. Scope

### In scope

- Certificate inventory, holder details, DIN / PAN / reference linkage.
- Certificate class / type, certifying authority / provider, token / device metadata.
- Issue, validity and expiry dates; status; renewal tracking.
- Entity assignment; custodian and storage location.
- Activity history; usage log with filing linkage.
- Tenant-scoped API, four screens, migrations, tests.

### Out of scope

- Storage of keys, certificate files, PINs or passwords (permanent exclusion).
- Signing, token drivers, browser or desktop signing utilities.
- DSC association / registration on the MCA portal and any MCA portal automation (PR-033 owns the integration boundary).
- Buying or renewing a certificate with a Certifying Authority.
- Reminder delivery channels (PR-015, PR-037); central audit log (PR-048); permission administration (PR-047).

---

## 5. Domain Model and Business Rules

> Statutory references are for orientation. Classes of certificate, validity periods, association procedures and
> form signing requirements change; authoritative values must be held in versioned compliance rules and form
> definitions and verified against current MCA and CCA notifications.

### 5.1 Background

- A DSC is issued to an individual by a Certifying Authority licensed by the Controller of Certifying Authorities
  under the Information Technology Act, 2000. It is normally held on a USB cryptographic token protected by a PIN.
- MCA e-forms are authenticated with the DSC of the persons the form requires (for example a director or
  designated partner, and a certifying professional where the form requires certification). Which roles must sign
  a given form version is form-definition data — in PracROC, `mca_form_signatory_rules` (PR-017) — and must not be
  hard-coded.
- Before it can be used on the MCA portal, a DSC is registered ("associated") against the holder's DIN, PAN or
  professional membership. A certificate that is valid but not associated cannot be used for filing; the mocks
  call this state "Not Associated".
- Certificates are issued for a limited validity period and must be renewed (in practice re-issued) before expiry.

### 5.2 Concepts

| Concept | Meaning | As built |
| --- | --- | --- |
| Certificate | One DSC issued to one holder | `dsc_certificates` |
| Holder | Person the certificate belongs to | `holder_name`, `holder_type`, `din`, `pan`, free-text `holder_reference_*`; no foreign key to director / professional records |
| Token | Hardware carrying the certificate | `token_name`, `token_serial_number`, `device_reference` |
| Custody | Who keeps the token and where | `custodian_name`, `storage_location` (current value only) |
| Assignment | Entity the certificate signs for, and in what role | `dsc_entity_links` |
| History | What happened to the certificate record | `dsc_history` |
| Usage | One use of the certificate for a filing or action | `dsc_usage_logs` |

### 5.3 Values in the code

No enum exists in the backend; all are strings upper-cased by the router. The frontend adds a display-only
validity state in `frontend/src/pages/dsc/components/dscShared.tsx` (`validity()`: `ACTIVE`, `EXPIRING_SOON`,
`EXPIRED`, `REVOKED`, with `EXPIRING_DAYS = 30`); it is never written back.

| Field | Values as built | Target vocabulary (`Planned`, configurable) |
| --- | --- | --- |
| `status` | default `ACTIVE`; the browser treats `EXPIRED` as expired and `REVOKED` / `CANCELLED` as revoked | `ACTIVE`, `EXPIRING_SOON` (derived), `EXPIRED` (derived), `REVOKED`, `SUSPENDED`, `NOT_ASSOCIATED`, `REVIEW_REQUIRED` |
| `renewal_status` | default `NOT_DUE`; no other value is written or interpreted by code | `NOT_DUE`, `DUE`, `IN_PROGRESS`, `RENEWED` |
| `holder_type` | free text; the Add DSC form offers `DIRECTOR`, `AUTHORISED_SIGNATORY`, `PROFESSIONAL`, `COMPANY` | `DIRECTOR`, `DESIGNATED_PARTNER`, `KMP`, `AUTHORISED_SIGNATORY`, `PROFESSIONAL`, `OTHER` |
| `dsc_entity_links.status` | default `ACTIVE`; the dashboard ignores `INACTIVE` links when counting "Not Associated" | `ACTIVE`, `ENDED` |
| `dsc_history.event_type` | `DSC_CREATED`, `STATUS_CHANGED`, `RENEWAL_UPDATED`, `DSC_USED`, plus any manual value | adds `ENTITY_ASSIGNED`, `ENTITY_UNASSIGNED`, `CUSTODY_CHANGED`, `REMINDER_SENT` |
| `dsc_usage_logs.result` | default `SUCCESSFUL`; free text; the usage screen also counts `SUCCESS`, `FAILED`, `FAILURE`, `CANCELLED` | `SUCCESSFUL`, `FAILED`, `CANCELLED` |

### 5.4 Business rules

| # | Rule | Status |
| --- | --- | --- |
| 1 | Every record belongs to exactly one tenant and is invisible to others | Built |
| 2 | Only owner / admin / superuser may create or change DSC data | Built |
| 3 | An assigned entity, and a filing referenced by a usage row, must belong to the same tenant | Built |
| 4 | Creation, status change, renewal change and usage each write a history row | Built |
| 5 | Usage rows are append-only | Partial — no update / delete route; not enforced in the database |
| 6 | Identity fields (holder, DIN, PAN, serial number) are fixed after creation | Built as a side effect of `DscUpdate`; no correction workflow exists |
| 7 | A serial number is unique within a tenant | Planned |
| 8 | Expiring-soon and expired states derive from `valid_to` and a configurable window | Partial — derived for display in the browser and counted in the MIS report, both with a hard-coded 30-day window; not configurable, not stored |
| 9 | A certificate that is expired, revoked, suspended or not associated cannot be recorded as successfully used, and blocks filing readiness | Planned |
| 10 | Usage may be recorded only for an entity the certificate is assigned to | Planned |
| 11 | Revocation, suspension and assignment changes go through maker-checker | Planned |
| 12 | No secret is ever accepted or stored | Built for columns and fields; Planned for free-text guard |

---

## 6. Architecture and Flow

```text
As built
--------
Browser (hash route #dsc …)
   │  axios client: Authorization: Bearer, X-Tenant-ID
   ▼
FastAPI router  backend/app/api/v1/dsc.py
   │  get_current_user → get_tenant_context → require_admin (mutations)
   │  query + rules inline in handlers
   ▼
SQLAlchemy models ── dsc_certificates ──< dsc_entity_links >── entities
                          │
                          ├──< dsc_history
                          └──< dsc_usage_logs >── filing_register, users

Target (not yet implemented)
----------------------------
Router → services/dsc (inventory, assignment, expiry, usage) → models
                │
                ├─ expiry evaluator (scheduled) → reminders (PR-015) → communications (PR-037)
                ├─ filing flow (PR-019/020/021) → usage log; readiness check before filing
                ├─ signatory rules (PR-017) → "is a valid DSC assigned for each required signatory?"
                ├─ MCA adapter (PR-033) → association status, read-only
                └─ audit events (PR-048), permission codes (PR-047)
```

---

## 7. Data Model Summary

Four tables: `dsc_certificates`, `dsc_entity_links`, `dsc_history` (revision `0023_dsc`) and `dsc_usage_logs`
(revision `0052_mca_filing_dsc_ext`, which also adds `custodian_name` and `storage_location` to
`dsc_certificates`). All carry an indexed `tenant_id`. There are no unique or check constraints.
Details: [DATABASE.md](DATABASE.md), [MIGRATION.md](MIGRATION.md).

---

## 8. API Summary

Eleven routes under `/api/v1/dsc`: list / create / read / patch certificates; tenant-wide and per-certificate
entity links; per-certificate history (list and manual append); usage (tenant-wide list and per-certificate
append). Reads need tenant membership; writes need the owner / admin / superuser role. No pagination, no delete.
Details: [API.md](API.md).

---

## 9. Frontend Summary

Hash routes `#dsc`, `#dsc/register`, `#dsc/usage-history` and `#dsc/<id>`, with a "DSC" sidebar group of three
children. All four screens are wired to the API (none renders `PendingScreen`); Dashboard, Register and Usage History
are built on the shared UI primitives with `useTenantQuery` (Add DSC on Dashboard and Register, Assign Entity on
Register, CSV export on Register and Usage History); Details is a legacy read-only page on the `Page` frame. Per-screen detail and the remaining gaps
against mock screens 7.1–7.3 under `specs/mockscreens/07-dsc/` are in [FRONTEND.md](FRONTEND.md).

---

## 10. Platform-Rule Compliance

| Rule | How this batch meets it | Where it does not yet |
| --- | --- | --- |
| No MCA form logic in UI components | The module holds no form logic; signatory requirements stay in PR-017 form definitions | Holder-type and class options and the validity labels are literals in `dscShared.tsx` |
| Configurable, versioned compliance rules | No statutory due date is involved | The 30-day expiry window is hard-coded twice (`EXPIRING_DAYS` in `dscShared.tsx`, `DSC_ALERT_DAYS` in `company_mis.py`); window and vocabularies must move to configuration |
| Tenant isolation | `tenant_id` on every table; every query filtered; cross-tenant references rejected | No HTTP-level isolation test |
| Audit sensitive mutations | Module history for create, status, renewal, usage | No actor on history; assignment and custody edits unrecorded; no central audit |
| Human review of AI-derived data | Not applicable — the module has no AI input | If DSC details are ever extracted from documents (PR-041), they must pass review first |
| Never overwrite filing evidence | Usage and history are insert-only through the API | Not database-enforced; rows cascade with the certificate |
| Schema through migrations | `0023_dsc`, `0052_mca_filing_dsc_ext` (merged into a single head by the empty `0053_mockscreen_merge`) | Single head not confirmed by running `alembic heads` |
| Integration adapters | No MCA or token coupling exists | Association status must come through the PR-033 adapter |
| Provenance of imported data | All data is manually entered | No source / provenance field for future imports |
| Maker-checker on critical workflows | — | Not implemented for revoke, suspend or assignment |
| Acceptance checklist | [ACCEPTANCE.md](ACCEPTANCE.md) | Not accepted |

---

## 11. Non-Functional Requirements

- **Security:** no secrets at rest or in transit through this module; PAN treated as sensitive. See [SECURITY.md](SECURITY.md).
- **Performance:** list routes paginated and index-backed; expiry scan uses an index on (`tenant_id`, `valid_to`). Not built.
- **Reliability:** expiry evaluation is idempotent and safe to re-run. Not built.
- **Auditability:** every change attributable to a user and time. Partial.
- **Usability / accessibility:** screens follow [DESIGN.md](../../DESIGN.md), with loading, empty and error states and keyboard-reachable actions.
- **Timezone:** validity dates are calendar dates; expiry comparison uses the tenant's business date (India Standard Time by default), not the server's UTC date. Not built.

---

## 12. Risks and Open Questions

1. Users may write a token PIN into a notes field. Mitigation is a guard plus UI notice; neither exists.
2. A manually maintained `status` can contradict `valid_to`. The screens hide this by deriving validity in the browser, but the API, the entity overview and any export of `status` still report the stored value.
3. PR-009 keeps `dsc_status` and `dsc_expiry_date` on a director's compliance status independently of this module. Which is the source of truth, and how are they reconciled?
4. Should a holder be linked by foreign key to `director_kmp_people` / professional records instead of free-text reference fields?
5. One person can hold several certificates over time. Is renewal a new row (new serial number) linked to the old one, or an edit of `valid_to`? The API currently allows only the edit, and the serial number cannot be changed.
6. Is usage recorded by PracROC's filing flow, by a future signing utility, or manually? Today only manual recording exists.
7. Should members without a filing role see custodian and storage location at all?
8. The screens' "Not Associated" means "not linked to any entity in PracROC", while the mocks and section 5.1 use it for MCA-portal association. Which meaning should the product carry, and where does association status come from (PR-033)?
9. The PR-053 report as generated on 2026-10-03 marks the "Filing -> SRN -> DSC" flow `PASS`; that is a source-presence scan, not evidence that usage is recorded by the filing flow.

---

## 13. Definition of Done

- [ ] All `REQ-DSC-*` requirements in [REQUIREMENTS.md](REQUIREMENTS.md) are `Built`.
- [ ] All criteria in [ACCEPTANCE.md](ACCEPTANCE.md) are demonstrated and signed off.
- [ ] The four screens match their mocks and use live data.
- [ ] Tests in [TESTING.md](TESTING.md) section 4 exist and pass in CI.
- [ ] The secrets rule is enforced by schema, guard, UI notice and test.
- [ ] Documentation in this folder matches the code.
