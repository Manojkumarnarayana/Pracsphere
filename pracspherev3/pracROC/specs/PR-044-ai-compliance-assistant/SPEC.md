# PR-044-ai-compliance-assistant — SPEC.md

## 1. Specification

| Field | Value |
|---|---|
| ID | PR-044 |
| Name | AI Compliance Assistant |
| Product | PracROC |
| Status | Partial — storage, review and screens built; grounded answering planned |
| Priority | Medium (AI layer; outside the first development milestone) |
| Type | Feature batch (backend + migration + frontend) |
| Dependencies | PR-001, PR-002, PR-003, PR-006, PR-043 (migration chain); PR-041/042/043 (sibling AI modules); target: PR-014 compliance engine, PR-015 calendar, PR-023 DSC, PR-009 directors as data sources |

---

## 2. Purpose

Give tenant users a place to ask compliance questions in natural language and receive answers that are
drawn only from their own tenant's PracROC records, cite those records, carry a confidence score and a list of
recommended actions, and remain under human review. The batch also preserves every question, answer, review
decision and status change so the conversation can be audited later.

The master plan lists the target questions:

```text
Which companies have overdue AOC-4?
Show directors with pending KYC.
Which DSCs expire this month?
Which filings need client approval?
What changed for ABC Pvt Ltd this year?
```

Each is a query over data owned by other PracROC modules (compliance engine, directors / KMP, DSC, filings,
entity history). The assistant is a *reader* of that data, never a writer of statutory records.

---

## 3. Objectives

1. Persist assistant sessions, messages and history per tenant, with provider / model / prompt provenance. — **Built**
2. Keep the original assistant text immutable and record every human review decision with a history event. — **Built**
3. Expose a tenant-scoped API for sessions, messages, a tenant-wide review queue and history. — **Built**
4. Provide a dashboard and session-detail screen. — **Partial** (read-only)
5. Answer natural-language questions from tenant-scoped data through a provider-neutral pipeline, with
   citations and guardrails. — **Planned**
6. Surface "Review Required" work so no AI answer is acted on without a human decision. — **Partial**
   (review queue endpoint exists; no UI)

---

## 4. Scope

### In

- Tables `ai_compliance_sessions`, `ai_compliance_messages`, `ai_compliance_history` (migration `0044_ai_compliance`).
- Router `backend/app/api/v1/ai_compliance.py`, ten routes under `/api/v1/ai-compliance`.
- Schemas in `backend/app/schemas/ai_compliance.py`.
- Screens `#ai-compliance` and `#ai-compliance/<session id>`; sidebar group "AI Assistant".
- Tests `backend/tests/test_ai_compliance_models.py` and the three `ai_compliance` functions in
  `backend/tests/test_access_ai_review_and_secrets.py`.

### Out

- Provider SDKs, API keys, prompt files (`backend/app/ai/prompts/` holds only `.gitkeep` and `__init__.py`).
- Any change to compliance rules, form definitions, filings or registers as a result of an answer.
- Client-portal exposure of the assistant (PR-040).
- Billing of AI usage (PR-038).

---

## 5. Domain model and business rules

### 5.1 Concepts

| Concept | Table | Meaning |
|---|---|---|
| Session | `ai_compliance_sessions` | One conversation thread, optionally about one entity and one module, owned by a user, reviewed by another |
| Message | `ai_compliance_messages` | One turn in the thread: a user question, an assistant answer, a system note or a reviewer comment |
| History event | `ai_compliance_history` | Append-only record of what happened to the session |

### 5.2 Status values

The columns are `String(40)`; nothing in the model, schema or migration restricts them. The values below are the
ones the code writes or the screens recognise. The router uppercases every incoming `status`, `review_status`,
`role`, `module_code` and `event_type`.

| Field | Values used by the code | Values documented but never set by the code |
|---|---|---|
| `ai_compliance_sessions.status` | `OPEN` (default; `SESSION_CREATED`), any value sent by `PATCH` | `REVIEW_REQUIRED`, `RESOLVED` (recognised by the dashboard counters and tag colours), `ARCHIVED` (not referenced anywhere in code) |
| `ai_compliance_sessions.review_status` | `PENDING` (default), any value sent by `PATCH` | `ACCEPTED`, `CORRECTED`, `REJECTED` |
| `ai_compliance_messages.role` | whatever the client posts, uppercased; the session screen colours `ASSISTANT` blue | `USER`, `SYSTEM`, `REVIEWER` |
| `ai_compliance_messages.review_status` | `PENDING` (default); set by `review_message` to the posted value | `ACCEPTED`, `CORRECTED`, `REJECTED` |
| `ai_compliance_history.event_type` | `SESSION_CREATED`, `SESSION_STATUS_CHANGED`, `MESSAGE_CREATED`, `MESSAGE_REVIEWED`, plus any admin-posted value | — |

Target (Planned): constrain these with Pydantic `Literal` types and database `CHECK` constraints; add
`REVIEW_REQUIRED` as the automatic session status once an `ASSISTANT` message is stored.

### 5.3 Lifecycle as built

```text
POST /sessions                      -> session.status = OPEN, review_status = PENDING (defaults; posted values win)
                                       history SESSION_CREATED (to_status = session.status)
POST /sessions/{id}/messages        -> message.review_status = PENDING (or posted value)
                                       session.last_message_at = now()
                                       history MESSAGE_CREATED (related MESSAGE <message id>)
PATCH /messages/{id}                -> review_status / reviewer_feedback / corrected_message_text / notes
                                       if review_status changed: reviewer_reference defaults to caller id,
                                       history MESSAGE_REVIEWED (from -> to, event_at = now())
PATCH /sessions/{id}                -> any updatable field
                                       if status changed: history SESSION_STATUS_CHANGED
POST /sessions/{id}/history         -> manual event (admin only)
```

### 5.4 Business rules enforced by the code

1. Every row carries `tenant_id = context.tenant.id`; every read filters on it.
2. `entity_id` on create must belong to the same tenant, otherwise `400 Invalid entity`. (`PATCH` cannot change `entity_id`.)
3. `confidence_score` must satisfy `0 ≤ x ≤ 1` (schema), stored as `Numeric(8,6)`.
4. `message_text` cannot be changed after creation: `AiComplianceMessageUpdate` has no `message_text` field;
   a reviewer's wording goes to `corrected_message_text`.
5. Mutations (`POST`, `PATCH`) require `membership_role ∈ {owner, admin, superuser}`; reads require membership.
6. `title` is required, 2–320 characters.

### 5.5 Business rules required by the target design (Planned)

- An `ASSISTANT` message must be produced by the server, never accepted from a client.
- An `ASSISTANT` message must carry at least one source reference whose record belongs to the tenant.
- Recommended actions are suggestions; executing one is a separate, audited user action in the owning module.
- Answers that touch statutory due dates, fees or thresholds must cite the versioned compliance rule
  (PR-014) they came from, not a model's memory.

---

## 6. Architecture and flow

### 6.1 As built

```text
Browser (#ai-compliance)             FastAPI /api/v1/ai-compliance              PostgreSQL
--------------------------           -----------------------------------        --------------------------
AiComplianceDashboardPage  --GET-->  list_sessions (tenant filter)   --------> ai_compliance_sessions
AiComplianceSessionPage    --GET-->  get_session / list_messages /   --------> ai_compliance_messages
                                      list_history                             ai_compliance_history
(no composer)                        create_session / create_message
                                     review_message / update_session
                                     create_history       (admin role)
                                     backend/app/ai/*  = placeholder comments
```

### 6.2 Target (not yet implemented), provider-neutral

```text
question --> guardrails.pre(question, tenant)        reject prompt-injection / off-topic / PII exfil
         --> planner: map question -> typed intents  (overdue filings, DSC expiry, KYC status, entity changes)
         --> retrievers: tenant-scoped SQL over PR-014 compliance items, PR-015 calendar, PR-023 dsc,
             PR-009 directors, PR-021 filing register, PR-006 entity history  (same tenant_id filters)
         --> prompt assembly from backend/app/ai/prompts/<name>@<prompt_version> with ONLY retrieved rows
         --> provider adapter (backend/app/ai/client.py): interface  complete(prompt, model) -> text, usage
             implementations chosen by configuration; no SDK types leak above the adapter
         --> guardrails.post(answer): must cite retrieved ids, no new numbers, confidence from retrieval coverage
         --> persist ASSISTANT message (source_references_json, recommended_actions_json, confidence_score,
             provider_name, model_name, prompt_version) ; session.status = REVIEW_REQUIRED
         --> reviewer accepts / corrects / rejects via PATCH /messages/{id}
```

Design constraints: the adapter boundary is the only place a vendor is named; prompts are versioned files whose
version is written to `prompt_version`; retrieval never joins across tenants; the model sees retrieved rows, not
raw tables; failures leave a `SYSTEM` message and a history event rather than a silent gap.

---

## 7. Data model summary

| Table | Key columns | FKs | Indexes |
|---|---|---|---|
| `ai_compliance_sessions` | `title`, `module_code`, `topic`, `context_json`, `status`, `review_status`, provenance, timestamps | `tenant_id → tenants.id CASCADE`, `entity_id → entities.id SET NULL` | `tenant_id`, `entity_id`, `status` |
| `ai_compliance_messages` | `role`, `message_text`, `source_references_json`, `recommended_actions_json`, `confidence_score`, provenance, review fields | `tenant_id → tenants.id CASCADE`, `session_id → ai_compliance_sessions.id CASCADE` | `tenant_id`, `session_id`, `review_status` |
| `ai_compliance_history` | `event_type`, `from_status`, `to_status`, `event_at`, related reference, `notes` | same two FKs | `tenant_id`, `session_id` |

Full column tables are in `DATABASE.md`.

---

## 8. API summary

Ten routes, all under `/api/v1/ai-compliance`, all requiring `Authorization: Bearer` and `X-Tenant-ID`:
sessions (list, create, read, update), session messages (list, create), tenant messages (list, review),
session history (list, create). Details, payloads and examples in `API.md`. A `POST /sessions/{id}/ask`
endpoint is proposed (Planned) for the server-side answering flow.

---

## 9. Frontend summary

Two wired screens: a sessions dashboard (counters + searchable table) at `#ai-compliance` and a session detail
view (context, conversation, activity history) at `#ai-compliance/<id>`. Both are read-only, use raw antd
components rather than the shared `ui` primitives, and have no loading / error handling beyond a single
"Loading compliance session..." text. The sidebar group "AI Assistant" also links the PR-041/042/043 screens.
Details in `FRONTEND.md`.

---

## 10. Platform-rule compliance

| Rule | How this batch meets it | Where it does not yet |
|---|---|---|
| 1 No MCA form logic in UI | No form logic exists in the screens | — |
| 2 Configurable compliance rules | The assistant stores answers; it does not compute due dates | Target retrieval must read PR-014 rules, not embed dates in prompts |
| 3 Tenant isolation | Every query filters `tenant_id`; `entity_id` validated against tenant; `tenant_id` on all three tables | `linked_reference_id` and ids inside `*_json` are not validated |
| 4 Audit sensitive mutations | Module-local history rows on create / status change / message create / review | Session `review_status` change is not recorded; no central audit log (PR-048) |
| 5 Human review before statutory use | Messages default to `PENDING`; review endpoint; original text immutable | No UI for review; nothing stops a client from posting `review_status=ACCEPTED` on create |
| 6 Never overwrite evidence | `message_text` cannot be edited; corrections stored separately | `AiComplianceSessionUpdate` can overwrite `context_json`, `notes` |
| 7 Migrations | `0044_ai_compliance` | — |
| 8 Integration adapters | No provider coupling exists | Adapter interface is Planned (`backend/app/ai/client.py` is empty) |
| 9 Provenance / versions | `provider_name`, `model_name`, `prompt_version` on sessions and messages | Values are client-supplied; no prompt registry |
| 10 Maker-checker | Owner / reviewer references exist; reviewer defaults to caller on review | No self-review check; reviewer may equal owner |
| 11 Acceptance checklist | `ACCEPTANCE.md` | Not accepted |

---

## 11. Non-functional requirements

- Lists must be bounded: `GET /messages` caps at `limit ≤ 500` (default 200); the three other list routes are
  unbounded (Planned: `limit` / `offset` or cursor).
- Answer latency, token budgets and cost accounting are Planned with the pipeline; usage counts should be
  stored per `ASSISTANT` message.
- All text columns are `Text`; no size cap on `message_text` or `context_json` (Planned: request size limit).
- Timestamps are timezone-aware (`DateTime(timezone=True)`); `last_message_at` is set with `datetime.now(timezone.utc)`.

---

## 12. Risks and open questions

1. A client can post an `ASSISTANT` message with any text and `review_status=ACCEPTED`; until answers are
   server-generated the table proves nothing about model behaviour.
2. `context_json`, `source_references_json`, `recommended_actions_json` are unstructured `Text`; a schema is
   needed before the frontend can render citations or actions safely.
3. Which module owns the cross-module retrieval queries (this module or each data-owning module)? Proposal:
   each owning module exposes a read-only, tenant-scoped "assistant view" function; PR-044 composes them.
4. Confidence semantics are undefined (model self-report vs. retrieval coverage). Proposal: coverage-based.
5. Open: should `member` roles be allowed to ask questions? Today only owner / admin can create a session or message.

---

## 13. Definition of done

- [x] Three tables, migration, models registered.
- [x] Ten tenant-scoped routes with admin gating on mutations.
- [x] Message review keeps original text and writes `MESSAGE_REVIEWED` history.
- [x] Dashboard and session screens are wired to the API client (no `PendingScreen`).
- [ ] Server-side, provider-neutral `ask` flow with tenant-scoped retrieval and citations.
- [ ] Frontend composer, suggested questions and review actions per mock 21.1.
- [ ] Enum / `CHECK` constraints on status, review status, role, event type.
- [ ] Pagination on all list routes.
- [ ] API-level tests incl. cross-tenant isolation; frontend unit test.
- [ ] `ACCEPTANCE.md` signed off.
