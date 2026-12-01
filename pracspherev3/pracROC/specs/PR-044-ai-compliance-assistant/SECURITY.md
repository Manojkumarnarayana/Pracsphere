# PR-044-ai-compliance-assistant — SECURITY.md

## 1. Purpose

Security properties of the AI Compliance Assistant as built, the controls the target design requires, and the
gaps between them. The module's distinctive risk is that it will eventually send tenant data to a language-model
provider and store the model's answers next to statutory records; today it stores only what clients post.
Consistent with root `SECURITY.md` (known gap: free-text `*_reference` actor fields for AI review).

---

## 2. Authentication

Every one of the ten handlers depends on `get_tenant_context`, which depends on `get_current_user`
(`backend/app/api/deps.py`): Bearer JWT decoded by `decode_access_token`, user must exist and be active.
Failures: 401 `Authentication required` / `Invalid access token` / `Invalid user`. No route is anonymous.

---

## 3. Tenant isolation

| Query | Scope |
|---|---|
| `list_sessions` | `AiComplianceSession.tenant_id == context.tenant.id` plus optional filters |
| `get_session_or_404` (used by get / patch / messages / history routes) | `id == session_id AND tenant_id == tenant.id` → 404, never 403, so existence of another tenant's session is not revealed |
| `create_session` entity check | `Entity.id == payload.entity_id AND Entity.tenant_id == tenant.id` → 400 `Invalid entity` |
| `list_messages`, `list_history` | session check **and** `tenant_id` + `session_id` filters on the child table |
| `list_tenant_messages` | `AiComplianceMessage.tenant_id == tenant.id`, bounded by `limit` |
| `review_message` | `AiComplianceMessage.id == message_id AND tenant_id == tenant.id` → 404 |

Every insert sets `tenant_id=context.tenant.id` from the verified context, never from the body (the schemas have
no `tenant_id` field). Tests `test_message_review_requires_admin_and_tenant_scope` and
`test_tenant_message_listing_is_scoped_and_limited` assert the compiled SQL contains
`ai_compliance_messages.tenant_id` and the tenant id parameter.

Not validated against the tenant: `linked_reference_id`, `related_reference_id`, `owner_reference`,
`reviewer_reference`, and any ids inside `context_json` / `source_references_json` /
`recommended_actions_json`. These are opaque strings; a client may store another tenant's identifiers, which
would then be displayed verbatim. Target (Planned): validate references by type against the owning module
with the tenant filter, and have the server, not the client, populate source references.

---

## 4. Authorization matrix

| Action | Required as built | Target |
|---|---|---|
| List / read sessions, messages, history, review queue | Tenant member (any `membership_role`) or superuser | `ai_compliance.read` |
| Create session | `owner` / `admin` / `superuser` (`require_admin`) | `ai_compliance.ask` (any user allowed to use the assistant) |
| Post a message (incl. `ASSISTANT` role) | `require_admin` | `USER` messages: `ai_compliance.ask`; `ASSISTANT` / `SYSTEM`: server only |
| Review a message | `require_admin` | `ai_compliance.review`, reviewer ≠ session owner |
| Update session (status, reviewer, notes, context) | `require_admin` | `ai_compliance.manage`; status transitions validated |
| Append manual history | `require_admin` | `ai_compliance.manage`; or remove the route and let the server own history |
| Configure provider / model | not applicable (no settings) | deployment configuration only, never per-request |

Permission codes above are proposals aligned with PR-047; none exist in code. A superuser bypasses membership
entirely (`membership_role = "superuser"`), which is platform behaviour from PR-003.

---

## 5. Sensitive data and PII

- Questions and answers will naturally contain company names, CIN / LLPIN, DIN, PAN, director names, DSC
  expiry dates and filing status — the same data classification as the master modules.
- `context_json` is arbitrary client text and is echoed in every session read; it must not be used to store
  credentials or tokens. There is no size limit.
- `owner_reference` / `reviewer_reference` may contain user ids or names; they are returned to any tenant member.
- Target controls (Planned): redact or tokenise PAN / Aadhaar-like patterns before a prompt leaves the
  platform; log prompts and completions in an audit store with the same retention as filing evidence;
  provider data-processing terms recorded per tenant before the assistant is enabled.

---

## 6. Audit requirements

As built: module-local `ai_compliance_history` rows for session creation, session `status` change, message
creation and message review (see `BACKEND.md` §8). Missing: session `review_status` change, any actor column,
central audit log (PR-048). Target: every review decision and every provider call (prompt hash, model,
`prompt_version`, token usage, latency) is an audit event carrying the acting user id and `X-Request-ID`.

---

## 7. Input validation

- Pydantic enforces lengths, `confidence_score ∈ [0,1]`, UUID types for `entity_id` and path ids;
  unknown statuses are accepted after upper-casing.
- `q` is parameterised through SQLAlchemy `ilike`; no raw SQL. `%` and `_` in `q` act as wildcards (benign).
- `limit` on `GET /messages` is bounded 1–500; other lists are unbounded (resource-exhaustion vector for a
  tenant with many rows; PR-057 MEDIUM).
- `message_text`, `context_json`, `notes` are unbounded `Text`; no request-size limit is applied at the router.

---

## 8. Module-specific rules

### 8.1 AI human-review rule (platform rule 5)

- Built: every message defaults to `review_status = PENDING`; the review schema cannot alter `message_text`;
  a review decision writes `MESSAGE_REVIEWED` with before / after status and the reviewer id;
  the dashboard counts `REVIEW_REQUIRED` sessions.
- Gap: a client may create a message already marked `ACCEPTED`; sessions never move to `REVIEW_REQUIRED`
  automatically; no UI exposes the review decision; nothing links an accepted answer to a statutory record,
  so today no AI output can become statutory data through this module (which is safe, but only because the
  pipeline does not exist).

### 8.2 Grounding and provider neutrality (target)

- The provider adapter must receive only retrieved, tenant-scoped rows and a versioned prompt; it must never
  receive database credentials, other tenants' rows, or free-form `context_json` without review.
- Provider identity and credentials live in deployment configuration; `provider_name` / `model_name` on the
  rows are labels for provenance, not configuration.
- Guardrails reject prompt-injection attempts in user questions and answers that cite ids not in the
  retrieval set. A failed guardrail stores a `SYSTEM` message and a history event.
- The UI and API description state that answers are assistive and not legal advice or MCA guidance.

### 8.3 Evidence immutability (platform rule 6)

Original assistant text is preserved; corrections are additive. There is no delete route. A cascade delete of
the tenant or session removes the record — acceptable for a tenant offboarding, otherwise `ARCHIVED` should be used.

---

## 9. Threats and mitigations

| Threat | As built | Target mitigation |
|---|---|---|
| Cross-tenant data read through session / message ids | Mitigated: tenant filter on every select, 404 on miss | Keep; add API tests with two tenants |
| Cross-tenant leakage through model context | Not applicable yet (no provider call) | Retrieval functions take `tenant_id` as a required argument; integration test asserts no row from tenant B appears in prompts for tenant A |
| Prompt injection via stored records (entity names, notes) | Not applicable yet | Treat retrieved text as data in the prompt; post-check citations; never execute recommended actions automatically |
| Forged assistant answers posted by an admin client | Possible (`role` free) | Server-only `ASSISTANT` / `SYSTEM` roles; reject them in `AiComplianceMessageCreate` |
| Self-review (owner approves own session) | Possible | Compare `reviewer` with `owner_reference` / creator id; require a second user |
| Enumeration / resource exhaustion on unbounded lists | Possible | Pagination with max page size |
| Secrets in `context_json` | Possible | Size limit, pattern-based rejection, no echo of `context_json` in list responses |
| Loss of history on a failed commit | Same transaction as the change | Acceptable; document that history is transactional |

---

## 10. Security gaps (summary)

1. Role-based rather than permission-based authorization; `member` cannot ask, `admin` can forge answers.
2. No reviewer ≠ owner check; `reviewer_reference` can be set by the client on create / update.
3. Session `review_status` changes are not audited; no actor id on history rows; no central audit log.
4. Opaque references and JSON columns are not validated against the tenant.
5. Three list routes are unbounded.
6. No provider configuration, secret handling, prompt logging or guardrails exist yet (all Planned).
7. No disclaimer in UI / OpenAPI that output is not legal advice.
