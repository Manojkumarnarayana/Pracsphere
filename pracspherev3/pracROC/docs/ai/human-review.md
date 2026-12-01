# Human Review of AI Output

This document defines the review and approval workflow that stands between AI output and statutory data in PracROC: who may review, the review states and transitions each AI module implements today, the audit trail a review must leave, how AI review should link to maker-checker approval (PR-016), what must be blocked until approval, and the known gap that reviewer reference fields are still client-supplied. It is for engineers on PR-041 to PR-044, PR-016 and PR-047, and for reviewers signing off AI features. General rules are in [ai-principles.md](ai-principles.md).

---

## 1. The rule

> Require human review for AI-derived statutory data. (`CLAUDE.md`)

A review is an explicit decision by an authenticated user on a specific AI item (field, issue, draft version or message), recorded with who, when, from-status, to-status and reason, with the original AI output kept unchanged. `DESIGN.md` section 9 requires accept and reject actions per item and in bulk, and that AI-derived statutory data is never shown as final.

---

## 2. Who may review

### 2.1 As built

Every mutation in the four AI routers, including review actions, calls a local `require_admin(context)`:

```python
def require_admin(context: TenantContext) -> None:
    if context.membership_role not in {"owner", "admin", "superuser"}:
        raise HTTPException(status_code=403, ...)
```

So only tenant owners and admins (and platform superusers) can run, edit or review AI items; any member can read them. The same people who create AI items can review them; there is no separation between preparer and reviewer, and no AI permission codes exist in `backend/app/core/rbac.py` or `backend/scripts/seed_permissions.py`. Tests `test_field_review_is_tenant_scoped_and_admin_only` and `test_message_review_requires_admin_and_tenant_scope` cover the 403 and tenant-scoped 404 paths (not executed in this review).

### 2.2 Target

Separate permissions, enforced with `require_permission_code` from `backend/app/core/rbac.py` (PR-047), for: run an AI job; review AI items (maker); approve a reviewed result for write-back or finalisation (checker). Proposed codes such as `ai.run`, `ai.review`, `ai.approve` are `Planned` and do not exist. The approver must not be the user who reviewed or edited the item for critical workflows.

---

## 3. Review states as built

All status columns are `String(40)` free text. Routers upper-case input but accept any value, and there is no transition check.

| Module | Item reviewed | Field | Default | Values used by tests / pages | Review handler | History event on change |
|--------|---------------|-------|---------|------------------------------|----------------|-------------------------|
| PR-041 extraction | `ai_extraction_fields` | `review_status` | `PENDING` | `ACCEPTED`, `REJECTED`, `CORRECTED` | `update_field` (`PATCH /ai-extraction/fields/{field_id}`) | `FIELD_REVIEWED` |
| PR-042 form checker | `ai_form_check_issues` | `status` | `OPEN` | review page sends `ACCEPTED`, `RESOLVED`, `OVERRIDDEN`; treats `OPEN`, `NEW`, `PENDING`, `PENDING_REVIEW` as open | `update_issue` (`PATCH /ai-form-check/issues/{issue_id}`) | `ISSUE_REVIEWED` |
| PR-043 drafting | `ai_drafting_versions` | `status` | `GENERATED` | `APPROVED` | `update_version` (`PATCH /ai-drafting/versions/{version_id}`) | `DRAFT_VERSION_STATUS_CHANGED` |
| PR-044 compliance | `ai_compliance_messages` | `review_status` | `PENDING` | `REJECTED` (test) | `review_message` (`PATCH /ai-compliance/messages/{message_id}`) | `MESSAGE_REVIEWED` |

Every job / session table also has `review_status` (default `PENDING`), `reviewed_at` and `reviewer_reference`, set through the job `PATCH`. Those PATCH handlers write history only when the job `status` changes; a change to the job's `review_status` leaves no history row and no reviewer default.

What the item-level handlers do on a status change:

| Behaviour | Extraction | Form checker | Drafting | Compliance |
|-----------|-----------|--------------|----------|------------|
| Default reviewer from session | user id, unless body supplies one | `full_name` or `email`, only if row has no reviewer yet | user id, unless body supplies one | user id, unless body supplies one |
| Explicit `null` status treated as "no change" | yes | no | yes | yes |
| Original AI output protected from update | `extracted_value` | `issue_message`, `current_value` | `generated_text` | `message_text` |
| Correction or reason stored beside original | `corrected_value` | `override_reason`, `reviewer_notes` (the AI's own `suggested_correction` is updatable, so it is not protected) | `edited_text`, `final_text` | `corrected_message_text` |
| Edits locked after decision | no | no | no | no |

Only one page offers review actions: `frontend/src/pages/ai-form-checker/AiFormCheckReviewPage.tsx` lets a user accept, resolve or override (with a reason) each finding, and "Complete Review" sets the job `review_status` to `REVIEWED` (blocked in the browser while findings are open; no server check and no history row). There are no bulk actions. The other seven pages under `frontend/src/pages/ai-*` are read-only, so extraction fields, draft versions and assistant messages can be reviewed only through the API.

---

## 4. Required audit trail

Each review must leave, at minimum:

| Element | As built | Target |
|---------|----------|--------|
| Reviewer identity | `reviewer_reference` string; session user only if the body omits it | Foreign key to `users`, always from the session (as `task_reviews.reviewer_user_id` and `xbrl_fact_mappings.reviewed_by_user_id` already do) |
| Time | `event_at` on extraction, drafting and compliance review history; `created_at` everywhere | Server time only |
| From / to status | Yes, on item review history | Yes, on item and job review |
| Item reference | `related_reference_type` (`FIELD`, `ISSUE`, `VERSION`, `MESSAGE`) and id | Same |
| Reason | `reviewer_notes`, `override_reason`, `reviewer_feedback` (optional) | Required for reject, override and correction |
| Original and corrected values | Kept in separate columns | Same, plus snapshot of the value written back |
| Central audit log | None (no audit service; `backend/app/audit/*` are placeholders) | Entry per review and per write-back (PR-048) |

History tables have no update or delete endpoints, but `POST .../history` on each module lets an admin append events with any content; target history is written by the server only.

---

## 5. Maker-checker linkage (PR-016)

As built, PR-016 provides `work_tasks` with `review_status` and `approval_status` (default `NOT_REQUIRED`), and `task_reviews` / `task_approvals` whose `reviewer_user_id` / `approver_user_id` come from the session in `backend/app/api/v1/work.py`. Root `SECURITY.md` notes that task review and approval can be set by any tenant member, with no reviewer role or self-approval check. Nothing links an AI job to a task: `work_tasks` has a free `module` string but no reference to an AI job.

Target flow:

```text
AI job completes -> task created (module = AI area, linked to job id), assigned to preparer
preparer reviews every item (maker)          -> task review recorded
job moves to REVIEWED; approver != preparer  -> task approval recorded (checker)
only then: write-back / finalise / send      -> audited, linked to job, item and task
```

---

## 6. What must be blocked until approved

1. Writing any extracted value into entity, director, shareholder, capital, register or financial statement records.
2. Changing MCA form instance data or readiness from an AI form-check finding; readiness stays with the validation engine (PR-018).
3. Marking a draft final, generating its document version, or sending it to a client.
4. Sending an AI answer outside the firm (client portal, email).
5. Any bulk action that applies more than one AI item.

As built these are "blocked" only because no write-back, finalisation or send path exists; no code checks review state.

---

## 7. Known gap: client-supplied reviewer fields

Root `SECURITY.md` states that actor fields are taken from the authenticated session, and lists as a known gap that "Free-text `*_reference` actor fields (security events, release acceptance, AI review) are still supplied by the client." In the AI routers this means:

- Create schemas accept `reviewer_reference`, `review_status` and decision timestamps, so a job or item can be created already accepted or approved, naming any reviewer, with no review history.
- Item review handlers keep a `reviewer_reference` supplied in the body instead of the session user.
- Job PATCH handlers accept `reviewer_reference`, `review_status` and `reviewed_at` from the body.

Remediation (`Planned`): drop reviewer and decision fields from create and update schemas; set reviewer from `context.user.id` into a user foreign key; force new items to the initial state; enforce transitions server-side.

---

## Related

- [ai-principles.md](ai-principles.md), [extraction.md](extraction.md), [form-checker.md](form-checker.md), [drafting.md](drafting.md), [compliance-review.md](compliance-review.md), [confidence-scoring.md](confidence-scoring.md)
- [PR-016 workflow and tasks](../../specs/PR-016-workflow-tasks/README.md), [PR-047 enterprise RBAC](../../specs/PR-047-enterprise-rbac/README.md), [PR-048 audit and security](../../specs/PR-048-audit-security/README.md), [PR-018 validation engine](../../specs/PR-018-validation-engine/README.md)
- Root [SECURITY.md](../../SECURITY.md) and [DESIGN.md](../../DESIGN.md) section 9

_Last reviewed: 2026-10-03 (static review of the working tree)._
