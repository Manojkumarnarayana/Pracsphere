# PR-042-ai-form-checker — ACCEPTANCE.md

## 1. Purpose

Acceptance criteria for the AI Form Checker batch. Each criterion is observable and testable. Acceptance is a human sign-off after the verification commands below have been run and their evidence captured; this document records the criteria, not a result. The original generator-era criteria ("form-check job can be created", "entity/form/source references can be stored", "provider/model/ruleset metadata can be stored", "field-level issues can be stored", "severity and status can be tracked", "suggested corrections can be stored", "override/reviewer metadata can be stored", "history can be stored", "dashboard/review UI exists", "migration and verification checks pass") are kept and expanded in section 4.

---

## 2. Acceptance Status

**Status:** ⬜ NOT ACCEPTED

Static review of the working tree on 2026-10-03: persistence, API, a read-only dashboard and a review page with accept / resolve / override / complete-review actions exist; AI execution, status enforcement, re-run / send-for-review, pagination and API tests do not. No command was executed in this review.

---

## 3. Dependencies

- `0041_ai_extraction` applied (PR-041) — `0042_ai_form_checker` revises it.
- A tenant, an `owner` / `admin` member and an `entities` row (PR-003, PR-004, PR-006).
- Backend running with `/api/v1`, frontend dev server (port 5190 per repo configuration).

---

## 4. Acceptance criteria

### 4.1 Persistence and migration

- [ ] `alembic upgrade head` creates `ai_form_check_jobs`, `ai_form_check_issues`, `ai_form_check_history` with the columns listed in `DATABASE.md`.
- [ ] `alembic downgrade -1` from `0042_ai_form_checker` drops the three tables and leaves `0041_ai_extraction` as head.
- [ ] Each table has `tenant_id` NOT NULL with FK `tenants.id ON DELETE CASCADE` and index `ix_ai_form_check_<table>_tenant_id`.
- [ ] `ai_form_check_issues.job_id` and `ai_form_check_history.job_id` FK `ai_form_check_jobs.id ON DELETE CASCADE`.

### 4.2 Jobs

- [ ] `POST /api/v1/ai-form-check/jobs` with `{"form_code":"aoc-4"}` by an `owner` returns `201`, `form_code` is `AOC-4`, `status` is `QUEUED`, `review_status` is `PENDING`, counts are `0`.
- [ ] The same POST writes one `ai_form_check_history` row with `event_type=FORM_CHECK_CREATED`, `to_status=QUEUED`.
- [ ] POST with an `entity_id` from another tenant returns `400` with `detail: "Invalid entity"`.
- [ ] POST by a `member` role returns `403`.
- [ ] `GET /api/v1/ai-form-check/jobs?status=queued&form_code=aoc-4` returns the job (filters uppercase their input).
- [ ] `PATCH /api/v1/ai-form-check/jobs/{id}` with `{"status":"review_required"}` returns `REVIEW_REQUIRED` and writes `FORM_CHECK_STATUS_CHANGED` with `from_status=QUEUED`.
- [ ] PATCH that does not change `status` writes no history row.
- [ ] `GET /api/v1/ai-form-check/jobs/{id}` from a second tenant's header returns `404`.

### 4.3 Issues

- [ ] `POST /api/v1/ai-form-check/jobs/{id}/issues` with `{"issue_message":"...","severity":"critical","validation_type":"master_data"}` returns `201` with `CRITICAL` / `OPEN` / `MASTER_DATA`.
- [ ] POST without `issue_message` returns `422` with `error.code = "validation_error"`.
- [ ] `GET .../issues?severity=critical` returns only that issue.
- [ ] `PATCH /api/v1/ai-form-check/issues/{issue_id}` with `{"status":"overridden","override_reason":"Value confirmed with client"}` returns `OVERRIDDEN`, sets `reviewer_reference` to the caller's full name when it was blank, and writes `ISSUE_REVIEWED` with `related_reference_type=ISSUE`, `related_reference_id=<issue id>`, `notes=<override_reason>`.
- [ ] PATCH on an issue of another tenant returns `404`.

### 4.4 History

- [ ] `GET /api/v1/ai-form-check/jobs/{id}/history` lists the rows newest first.
- [ ] `POST .../history` with `{"event_type":"note_added","notes":"..."}` returns `201` with `NOTE_ADDED`.

### 4.5 Frontend

- [ ] Sidebar "AI Assistant → AI Form Checker" opens `#ai-form-checker`; cards "Form Checks", "Awaiting Review", "Errors Found", "Critical Findings" reflect the listed rows.
- [ ] Clicking a row's form code navigates to `#ai-form-checker/<id>` and shows the job details, finding cards, Findings by Severity, Check Coverage, the Findings table, the Selected Finding panel and Review History.
- [ ] Dashboard Form / Review Status selects and search (form code, reference, company name) narrow the table.
- [ ] On the review page, Accept Finding, Mark Resolved and Override with Reason (reason ≥ 5 characters) change the issue status and add an `ISSUE_REVIEWED` row to Review History; Complete Review is disabled while any finding is open and sets `review_status` to `REVIEWED`.
- [ ] A `member` clicking a review action sees the error message and the issue is unchanged (API `403`).
- [ ] `npx tsc --noEmit` and `npm run build` succeed for the frontend.

### 4.6 Target items (must be built or explicitly deferred before acceptance)

- [ ] Status / severity vocabulary enforced (`422` on an unknown value) and `override_reason` required for `OVERRIDDEN`.
- [ ] Job counts recomputed from issues on every issue write.
- [ ] Review page adds Dismiss, Send for Review and Re-run Check; issue statuses written by the UI (`ACCEPTED`, `RESOLVED`, `OVERRIDDEN`) and `review_status` `REVIEWED` reconciled with the specified vocabulary; a `review_status` change writes history.
- [ ] List routes paginated (`limit` ≤ documented maximum).
- [ ] Permission codes replace `require_admin`; reviewer recorded as `user_id`.
- [ ] Provider adapter and worker produce issues; deterministic PR-018 result shown alongside and taking precedence.

---

## 5. Required verification commands

```bash
cd backend && python -m alembic upgrade head
cd backend && python -m alembic heads
cd backend && python -m pytest tests/test_ai_form_checker_models.py -q
cd backend && python -m pytest tests/test_mca_slice_endpoints.py -q -k ai_issue_review
cd backend && python -c "import app.main"
cd frontend && npx tsc --noEmit
cd frontend && npm run build
```

Manual API walk-through (replace placeholders):

```bash
curl -s -X POST http://127.0.0.1:8010/api/v1/ai-form-check/jobs \
  -H "Authorization: Bearer $TOKEN" -H "X-Tenant-ID: $TENANT" \
  -H "Content-Type: application/json" \
  -d '{"form_code":"aoc-4","form_instance_reference":"AOC4-FY2025-26-001","provider_name":"generic-llm","model_name":"model-x","ruleset_version":"2026.1"}'
```

---

## 6. Evidence to capture

- Alembic output showing `0042_ai_form_checker` applied and `alembic heads` output.
- pytest summary lines for the two test files.
- HTTP transcripts (status code + body) for each criterion in 4.2–4.4, including the `403`, `400`, `404`, `422` cases and the cross-tenant case.
- Screenshots of `#ai-form-checker` and `#ai-form-checker/<id>` with at least one `CRITICAL` issue, compared with `specs/mockscreens/06-mca-roc/6.1 ai-form-checker.png`.
- `tsc` and `build` outputs.

---

## 7. Sign-off

| Role | Name | Date | Decision |
| --- | --- | --- | --- |
| Product owner | | | |
| Backend lead | | | |
| Frontend lead | | | |
| Security reviewer | | | |
| Company-secretarial SME | | | |
