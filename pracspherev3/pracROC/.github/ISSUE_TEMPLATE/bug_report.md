---
name: Bug report
about: Report incorrect behaviour in PracROC (backend, frontend, data or compliance logic)
title: "[Bug] <module>: <short description>"
labels: bug, triage
assignees: ""
---

<!--
Do not include real client data: no real company or LLP names, CIN / LLPIN / DIN / PAN values, partner or director
details, DSC files, passwords, tokens or screenshots showing live records. Use invented sample data.
Security vulnerabilities must NOT be reported here; report them privately to the repository owners (see CONTRIBUTING.md). SECURITY.md describes current security behaviour and known gaps.
-->

## Summary

<!-- One or two sentences: what is wrong and where. -->

## Environment

- Environment: <!-- local / development / staging / production (value of APP_ENV) -->
- Commit or release: <!-- git SHA or tag -->
- Browser and version (frontend issues): <!-- e.g. Chrome 129 -->
- Backend started with: <!-- e.g. scripts/runbackend.py, uvicorn, Docker -->
- Database migration head (if known): <!-- output of `python -m alembic heads` -->

## Tenant / role context

<!-- Describe the context without real data. -->

- Tenant: <!-- e.g. "test tenant A" (never a real client's name) -->
- Membership role: <!-- owner / admin / member, or platform superuser; plus any assigned RBAC role. Client-portal users are a separate account type: say so if relevant -->
- Entity type involved: <!-- company / LLP / none -->
- Does it happen for another tenant or role? <!-- yes / no / not tried -->

## Steps to reproduce

1. <!-- e.g. Sign in as an admin of test tenant A -->
2. <!-- e.g. Open #llp-compliance and select a workspace -->
3. <!-- e.g. Change Form 11 status to FILED -->
4.

## Expected behaviour

<!-- What should have happened, with the spec reference if one exists (e.g. specs/PR-029-llp-compliance/REQUIREMENTS.md, REQ-LLPC-...). -->

## Actual behaviour

<!-- What happened instead. Include the HTTP status and the error body if an API call failed. -->

## Logs and request ID

<!--
Every API response carries an X-Request-ID header, and error bodies include error.request_id.
Paste the request ID and the matching backend log lines. Redact tokens, personal data and identifiers.
-->

- X-Request-ID:
- Endpoint and method: <!-- e.g. PATCH /api/v1/llp-compliance/{workspace_id} -->
- Error body:

```text
(paste redacted log lines or error body here)
```

## Severity

- [ ] Critical: data loss, cross-tenant exposure, filing evidence overwritten, or service down
- [ ] High: a core filing or compliance workflow is blocked, with no workaround
- [ ] Medium: incorrect behaviour with a workaround
- [ ] Low: cosmetic, copy or minor usability issue

## Module / spec

- Module or screen: <!-- e.g. LLP compliance, #llp-compliance -->
- Spec folder: <!-- e.g. specs/PR-029-llp-compliance/ -->
- Files involved (if known): <!-- e.g. backend/app/api/v1/llp_compliance.py -->

## Compliance or data-integrity impact

<!-- Tick all that apply and explain below. -->

- [ ] A statutory due date, status or form value shown to users is wrong
- [ ] Filing evidence (SRN, challan, acknowledgement, filed document) was changed, lost or mis-linked
- [ ] Data from one tenant was visible to or changed by another tenant
- [ ] A change was made without the expected history or audit record
- [ ] AI-derived data became statutory data without human review
- [ ] None known

Details:
