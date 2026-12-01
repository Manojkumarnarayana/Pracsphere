# PR-062-company-incorporation — README.md

## Overview

**PR-062 — New Company Incorporation** tracks a private limited company from client onboarding through SPICe+ name reservation (Part A), the application (Part B and linked forms), the Certificate of Incorporation, and the first 180 days of post-incorporation compliance.

A proposed company is an ordinary `entities` row with status `INCORPORATION_IN_PROGRESS` and no CIN, incorporation date, PAN or TAN. Its **incorporation case** carries the pre-incorporation workflow: ten ordered stages, the name reservation trail, the subscriber / director table with a KYC pack, a document checklist, capital and fee helpers, and the Part B filing evidence. On the Certificate of Incorporation the same entity becomes `ACTIVE`, the first directors enter Directors & KMP, and post-incorporation Work tasks are raised from versioned compliance rules. Nothing is rebuilt: Entities, Directors & KMP, DSC, Documents, Work and the compliance rule engine are reused.

The brief is [docs/INCORPORATION_WORKFLOW_CLAUDE_CODE_PROMPT.md](../../docs/INCORPORATION_WORKFLOW_CLAUDE_CODE_PROMPT.md). Out of scope: automating the MCA portal, entering identity numbers on the portal, DSC signing and payment.

> Statutory references are for orientation. Time limits, fees, thresholds and form versions change; the authoritative values are held in the versioned parameter set and rule files under `compliance-rules/incorporation/` and must be verified against current MCA notifications before reliance (every file has `verified_by: null` today).

---

## Specification ID

```text
PR-062
```

Requirement code used in this folder: `INC` (for example `REQ-INC-BE-001`).

---

## Status

| Area | Status | Evidence path |
| --- | --- | --- |
| Proposed company (entity without CIN / date) | Built | `create_incorporation()` in `backend/app/api/v1/incorporations.py` |
| Five tables and migration `0062_incorporation_workflow` | Built | `backend/app/models/incorporation_*.py`, `backend/migrations/versions/0062_incorporation_workflow.py` |
| Versioned workflow definition and statutory parameters | Built (unverified values) | `compliance-rules/incorporation/spice-plus.parameters.json`, `backend/app/services/incorporation/parameters.py` |
| Post-incorporation rules on the `INCORPORATION_DATE` basis | Built (unverified values) | `compliance-rules/incorporation/incorporation.rules.json` |
| Name reservation trail, resubmission, fresh attempts, expiry, extension, stage gate | Built | `backend/app/services/incorporation/names.py` |
| Validation rules (contacts, holdings, capital, DIN places, age, pin / state, proof age, DSC PAN) | Built | `backend/app/services/incorporation/validation.py`, `pincode.py` |
| Identity numbers encrypted, masked, permission-gated reveal with audit | Built | `backend/app/core/pii.py`, `reveal_identity()` |
| Document checklist through the Documents module (append-only versions) | Built | `upload_checklist_document()` |
| Excel import with missing / unmapped report | Built | `backend/app/services/incorporation/importer.py`, `xlsx.py` |
| Conversion to Active, directors, Work tasks | Built | `convert_to_active()`, `raise_post_incorporation_tasks()` |
| Pipeline list / board and case workspace | Built | `frontend/src/pages/incorporation/` |
| Share capital module records (shareholders, allotment) at conversion | Planned | Conversion creates directors only |
| Company Master profile at conversion | Planned | Entity page shows Company Master as not yet set up |
| Linked forms prepared through the MCA form engine | Planned | Linked forms are listed with signing order; no form instances are created |
| Permission code `incorporation.identity.view` seeded in the RBAC catalogue | Planned | Checked when granted; owner / admin / superuser see identity numbers |

---

## Known Gaps

- Every statutory value is an unverified draft (`verified_by: null`); the UI says so on the fee helper.
- Validity extension (Rule 9A) is recorded only; the fee is not checked against the paid challan.
- Conversion does not create shareholder, allotment or share certificate records; the share certificate task tells the team to do it.
- The list endpoint evaluates every case in turn (several queries per case); fine for tens of cases, not for thousands.
- Director master rows created at conversion store PAN in clear text, as the existing Directors & KMP module does.

---

## Files in this folder

[SPEC.md](SPEC.md) · [REQUIREMENTS.md](REQUIREMENTS.md) · [ACCEPTANCE.md](ACCEPTANCE.md) · [API.md](API.md) · [DATABASE.md](DATABASE.md) · [FRONTEND.md](FRONTEND.md) · [BACKEND.md](BACKEND.md) · [SECURITY.md](SECURITY.md) · [TESTING.md](TESTING.md) · [MIGRATION.md](MIGRATION.md) · [CHECKLIST.md](CHECKLIST.md)

## Related

- [PR-006-entity-master](../PR-006-entity-master/README.md), [PR-009-directors-kmp](../PR-009-directors-kmp/README.md), [PR-013-documents](../PR-013-documents/README.md), [PR-014-compliance-engine](../PR-014-compliance-engine/README.md), [PR-016-workflow-tasks](../PR-016-workflow-tasks/README.md), [PR-023-dsc](../PR-023-dsc/README.md)
- [compliance-rules/README.md](../../compliance-rules/README.md)

_Last reviewed: 2026-10-09 (static review of the working tree, plus the test runs recorded in TESTING.md)._
