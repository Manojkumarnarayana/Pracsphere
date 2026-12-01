# PR-044-ai-compliance-assistant — ACCEPTANCE.md

## 1. Purpose

Human sign-off criteria for the AI Compliance Assistant batch. Each criterion is observable through a request,
a query, a screen or a file. The batch is accepted only when every box is ticked by a reviewer who ran the
verification commands; this document records none of that as done.

---

## 2. Acceptance Status

**Status:** ⬜ NOT ACCEPTED

Static review on 2026-10-03 found the storage / review layer, migration and two screens present, and the
natural-language answering pipeline absent. Criteria in §4.6 and §4.7 cannot be met by the current code.

---

## 3. Dependencies that must already be accepted

- PR-001 foundation, PR-002 authentication, PR-003 tenancy (headers, error envelope, membership checks).
- PR-006 entity master (`entities` table referenced by `entity_id`).
- PR-043 AI drafting (migration `0043_ai_drafting` precedes `0044_ai_compliance`).

---

## 4. Acceptance criteria

### 4.1 Schema and migration

- [ ] `alembic upgrade head` on an empty database creates `ai_compliance_sessions`, `ai_compliance_messages`,
      `ai_compliance_history` with the columns listed in `DATABASE.md`.
- [ ] Indexes `ix_ai_compliance_sessions_{tenant_id,entity_id,status}`,
      `ix_ai_compliance_messages_{tenant_id,session_id,review_status}`,
      `ix_ai_compliance_history_{tenant_id,session_id}` exist.
- [ ] Deleting a session cascades to its messages and history; deleting an entity nulls `entity_id`.
- [ ] `alembic downgrade 0043_ai_drafting` (run when `0044_ai_compliance` is current) drops the three tables and
      leaves `alembic current` at `0043_ai_drafting`.

### 4.2 Sessions API

- [ ] `POST /api/v1/ai-compliance/sessions` with `{"title": "Overdue AOC-4 check"}` as a tenant `owner` returns
      201, `status = "OPEN"`, `review_status = "PENDING"`, and one `SESSION_CREATED` history row exists.
- [ ] The same call as a tenant `member` returns 403 with `detail = "AI compliance administration permission required"`.
- [ ] `POST` with an `entity_id` belonging to another tenant returns 400 `Invalid entity`.
- [ ] `GET /api/v1/ai-compliance/sessions?status=open&module_code=dsc` matches case-insensitively and returns
      only the caller's tenant rows, newest `last_message_at` first.
- [ ] `GET` / `PATCH /api/v1/ai-compliance/sessions/{id}` with another tenant's id returns 404.
- [ ] `PATCH` changing `status` to `RESOLVED` writes `SESSION_STATUS_CHANGED` with `from_status = "OPEN"`.

### 4.3 Messages API

- [ ] `POST /api/v1/ai-compliance/sessions/{id}/messages` with `{"role": "user", "message_text": "..."}` returns
      201 with `role = "USER"`, updates the session's `last_message_at`, and writes `MESSAGE_CREATED` with
      `related_reference_type = "MESSAGE"`.
- [ ] `confidence_score = 1.5` is rejected with 422.
- [ ] `GET /api/v1/ai-compliance/messages?role=assistant&review_status=pending&limit=25` returns at most 25
      tenant rows, newest first; `limit=0` and `limit=501` are rejected with 422.
- [ ] `PATCH /api/v1/ai-compliance/messages/{id}` with `{"review_status": "rejected", "reviewer_feedback": "Wrong section cited"}`
      leaves `message_text` unchanged, sets `review_status = "REJECTED"`, fills `reviewer_reference` with the
      caller's user id, and writes `MESSAGE_REVIEWED` with `event_at` set.
- [ ] A `PATCH` body containing `message_text` does not alter the stored text (field ignored by the schema).

### 4.4 History API

- [ ] `GET /api/v1/ai-compliance/sessions/{id}/history` returns events newest first for a tenant-owned session
      and 404 for another tenant's session.
- [ ] `POST /api/v1/ai-compliance/sessions/{id}/history` as admin stores `event_type`, `from_status`,
      `to_status` upper-cased; as `member` returns 403.

### 4.5 Frontend

- [ ] `#ai-compliance` renders counters Sessions / Open / Review Required / Resolved and a table whose rows
      navigate to `#ai-compliance/<id>`; the search box filters by title, topic or linked reference.
- [ ] `#ai-compliance/<id>` renders Session Context, Conversation (with `corrected_message_text` preferred over
      `message_text` and reviewer feedback shown) and Activity History.
- [ ] Sidebar group "AI Assistant" is highlighted on both routes; "AI Assistant Home" links to `#ai-compliance`.
- [ ] Switching the active organisation re-fetches with the new `X-Tenant-ID` and never shows the previous tenant's rows.

### 4.6 Human review and grounding (target; not met by current code)

- [ ] An `ASSISTANT` message can only be produced by the server-side answering flow, not by a client `POST`.
- [ ] Every stored `ASSISTANT` message cites at least one tenant-owned record in `source_references_json`,
      and the session moves to `REVIEW_REQUIRED`.
- [ ] The session screen offers Accept / Correct / Reject on each `ASSISTANT` message and shows citations,
      recommended actions and confidence.
- [ ] The UI and the OpenAPI description state that answers are assistive, not legal advice or MCA guidance.

### 4.7 Natural-language querying (target; not met by current code)

- [ ] The five master-plan questions (`SPEC.md` §2) return answers whose cited rows all belong to the caller's tenant.
- [ ] The provider can be switched by configuration without code changes above `backend/app/ai/client.py`.
- [ ] A pipeline failure stores a `SYSTEM` message and a history event; no partial answer is shown as complete.

### 4.8 Tests and quality

- [ ] `python -m pytest tests/test_ai_compliance_models.py tests/test_access_ai_review_and_secrets.py -q` passes.
- [ ] API-level tests for the criteria in §4.2–4.4 exist and pass.
- [ ] `npx tsc --noEmit` and `npm run build` succeed in `frontend/`.
- [ ] PR-057 `UNBOUNDED_QUERY` / `PAGINATION` findings for `ai_compliance.py` are resolved.
- [ ] PR-058 LOW findings for both pages (loading, error, raw identifier, responsive) are resolved.

---

## 5. Verification commands

```bash
cd backend && python -m alembic upgrade head
cd backend && python -m alembic heads
cd backend && python -m pytest tests/test_ai_compliance_models.py tests/test_access_ai_review_and_secrets.py -q
cd frontend && npx tsc --noEmit
cd frontend && npm run build
```

```http
POST /api/v1/ai-compliance/sessions HTTP/1.1
Authorization: Bearer <owner token>
X-Tenant-ID: <tenant uuid>
Content-Type: application/json

{"title": "Overdue AOC-4 check", "module_code": "annual_filing", "topic": "AOC-4"}
```

None of these commands were executed for this document.

---

## 6. Evidence to capture

- Alembic output showing `0044_ai_compliance` applied and `alembic heads` showing a single head.
- `psql \d ai_compliance_sessions` (and the other two tables) output.
- HTTP transcripts (request + response, with `X-Request-ID`) for each criterion in §4.2–4.4, including the
  403, 400, 404 and 422 cases, run as two different tenants.
- Screenshots of `#ai-compliance` and `#ai-compliance/<id>` at 1440 px and 1024 px width.
- pytest and tsc / build logs.

---

## 7. Sign-off

| Role | Name | Date | Decision |
|---|---|---|---|
| Product owner | | | |
| Backend reviewer | | | |
| Frontend reviewer | | | |
| Security reviewer | | | |
| Compliance (CS) reviewer | | | |
