# PR-025-resolutions-minutes — SECURITY.md

## 1. Purpose

This document records the security posture of **PR-025 — Resolutions & Minutes**: how requests are authenticated, how tenant isolation is enforced in each query, who may do what, how statutory records are protected from being overwritten, and where the built code falls short of the target. Platform-level behaviour is described in the root [SECURITY.md](../../SECURITY.md); this document covers what is specific to the module. Statements are from reading the code; nothing was executed.

---

## 2. Authentication

Every route depends on `get_tenant_context` (`backend/app/core/tenancy.py`), which depends on `get_current_user` (`backend/app/api/deps.py`). A request without a valid `Authorization: Bearer` access token, or for an inactive or unknown user, is rejected with 401 before any handler code runs. The module defines no public route.

---

## 3. Tenant isolation

### 3.1 Query scoping as built

| Handler | Scoping |
|---|---|
| `list_resolutions` | `Resolution.tenant_id == context.tenant.id` before any optional filter |
| `get_resolution`, `update_resolution`, both history handlers | `get_resolution_or_404` filters `id` and `tenant_id` together; history rows also filtered on `tenant_id` |
| `create_resolution` | Entity looked up with `Entity.tenant_id == context.tenant.id`; meeting through `get_meeting_or_404`; new rows take `tenant_id` from the context |
| `get_minutes`, `create_minutes`, `list_minutes_versions`, `list_minutes_comments`, `create_minutes_comment` | `get_meeting_or_404` first, then `tenant_id` filter on the minutes, versions or comments |
| `update_minutes` | `MeetingMinutes.id` and `tenant_id` together (asserted by `test_minutes_lookup_is_scoped_to_the_callers_tenant`) |
| `update_minutes_comment` | `MeetingMinutesComment.id` and `tenant_id` together |

No request schema contains `tenant_id`, and no response schema exposes it. Versions and comments copy `tenant_id` from the context.

### 3.2 Cross-tenant reference validation

- `entity_id` of another tenant → 400 `Invalid entity`.
- `meeting_id` of another tenant → 404 `Meeting not found`; same tenant but different entity → 400 `Meeting does not belong to entity`.
- A resolution, meeting, minutes or comment id of another tenant returns 404, so existence is not disclosed.
- List filters `entity_id` and `meeting_id` apply on top of the tenant filter.

### 3.3 Limits

- Isolation is enforced only in application code: no row-level security, no composite foreign key tying a child's `tenant_id` to its parent's.
- A platform superuser bypasses membership and passes `require_admin` for any tenant.
- Only `update_minutes` has a test that inspects the tenant filter; no HTTP-level isolation test exists.

---

## 4. Authorization matrix

| Action | Required as built | Target |
|---|---|---|
| List / read resolutions, history | Any tenant member | `resolutions.read` (proposal), optionally scoped to assigned entities |
| Create / update resolution | `owner`, `admin`, `superuser` (`require_admin`) | `resolutions.create` / `resolutions.update` |
| Revise wording of a final / decided resolution | Admin plus a revision note | Separate privilege or supersede flow |
| Read minutes, versions, comments | Any tenant member | `minutes.read`; draft minutes restricted to the secretarial team |
| Create / edit minutes | Admin | `minutes.draft` |
| Mark reviewed / approved | Admin via the generic patch | `minutes.approve`; approver differs from drafter and reviewer |
| Mark signed | Admin via the generic patch | `minutes.sign` |
| Add / resolve review comment | Admin | Reviewers (including non-admins) may comment |
| Append manual history | Admin | Restricted; manual notes kept distinct from system events |
| Delete | Not possible (no route) | Not offered for statutory records |

The permission codes in the Target column are proposals; none exists in `backend/scripts/seed_permissions.py`, and the router uses neither `core/permissions.py` nor `core/rbac.py`. The frontend has no permission-aware helper. `docs/audits/pr056-security-auth-hardening.md` lists the `require_admin` guard in `resolutions.py` as an Info `AUTHORIZATION` item to confirm.

---

## 5. Sensitive data

| Data | Sensitivity | Handling as built |
|---|---|---|
| `resolution_text`, `minutes_text`, version snapshots, `previous_resolution_text` | Confidential board and shareholder deliberations; may be price-sensitive or personal | Plain `TEXT`; readable by every tenant member, including all prior versions |
| Votes, `voting_method` | Confidential | Same |
| `signatory_name`, `author_name`, `changed_by_name`, `actor_name`, `resolved_by_name` | Personal data (names) | Stored as free text |
| `ai_source_reference` | Internal job reference | Free text |
| `document_reference` | Pointer to the signed copy | Free text; no access control of its own |

Target: draft minutes and unpassed resolutions visible only to authorised roles; no minutes or resolution text in logs; signed copies held in PR-013 document storage with their own access checks.

---

## 6. Audit requirements

| Requirement | As built |
|---|---|
| Record creation, wording revision and status change of a resolution | Built — `resolution_history` with `actor_name` |
| Record minutes creation and every change | Built — `meeting_minutes_versions` with `changed_by_user_id` and `changed_by_name` |
| Record the acting user as an id on resolution history | Not built — `actor_name` string only |
| Record before / after for votes, dates, result, filing flag | Not built |
| Append-only history and versions | Partial — no update or delete route; admins can append arbitrary, back-dated manual resolution events; no database protection; cascades delete them |
| Central audit-log entry | Not built — `backend/app/audit/*` are placeholders |

---

## 7. Input validation

- Pydantic enforces types, required fields, UUID and date formats and maximum lengths; failures return 422 with input values stripped by `validation_exception_handler`.
- SQLAlchemy binds all values as parameters; no raw SQL is built from input.
- Not validated: status vocabularies, numeric votes, date ordering, `form_code` against form definitions, size of the two text columns, explicit `null` for `status` / `result` / `filing_required` on a resolution patch.
- `minutes_text` and `resolution_text` are rendered by React as text (`whiteSpace: 'pre-wrap'` / textarea), not as HTML. A rich-text editor would need output sanitisation.

---

## 8. Module-specific rules

1. **Evidence immutability.** Platform rule 6 (never overwrite filing evidence). As built: approved / signed minutes and final / decided resolutions cannot have their wording changed without a revision note; every change keeps the previous text in `meeting_minutes_versions` or `resolution_history`; revising signed minutes reopens them as a new draft and cannot carry the old approval or signature. Gaps: other fields of a decided resolution remain editable; the signed copy is not stored as an immutable document; history rows are protected only by the absence of routes.
2. **Maker-checker.** Platform rule 10. Not built: one admin can draft, review, approve and sign; no reviewer or approver id is stored; open review comments block approval only in the UI.
3. **AI-derived text.** Platform rule 5. As built: minutes with `ai_source_reference` cannot be approved unless `review_status` is a reviewed value, and the reference cannot be cleared. Gap: the same admin can set the reviewed status and the approval in one request (the UI's `Approve Minutes` does so), and no reviewer identity is recorded, so the guard proves a status value rather than an independent human review. No AI drafting caller exists yet.
4. **Filing linkage.** `filing_required` and `form_code` must come from versioned compliance rules and form definitions. As built they are user-entered metadata with no downstream effect.
5. **Retention.** No delete route, but `ON DELETE CASCADE` from `meetings`, `entities` and `tenants` removes minutes, resolutions, versions, comments and history.

---

## 9. Threats and mitigations

| Threat | Mitigation as built | Residual gap |
|---|---|---|
| Cross-tenant read or write by id guessing | Tenant filter on every query; 404 for foreign ids | No HTTP-level test; no database policy |
| Linking a resolution to another tenant's meeting or entity | Validated in `create_resolution` | `meeting_id` cannot be changed later |
| Unauthorised mutation by a regular member | `require_admin` on all writes (`test_minutes_updates_require_admin`) | Coarse role set; no per-entity scoping |
| Silent rewriting of signed minutes or passed resolutions | 409 without revision note; prior text retained | Notes are free text; any admin may revise |
| Backdating or falsifying approval / signature | Every change snapshotted with actor | Any admin can set `approved_on`, `signed_on`, `signing_status` without prior approval |
| Approving AI-drafted minutes without review | Reviewed-status guard | Self-asserted in the same request |
| Fabricated history entries | `actor_name` recorded on manual entries | Any `event_type` and `event_at` accepted |
| Bulk extraction through unbounded lists | Tenant filter | No pagination or rate limit (PR-057 Medium findings) |
| Loss of statutory records through cascade delete | No delete route in this module | Cascades from parent deletes |
| Information leakage in errors | Standard error body without stack traces | — |

---

## 10. Security gaps

1. No maker-checker and no server-enforced approval sequence.
2. Self-asserted human review for AI-sourced minutes.
3. Non-wording fields of decided resolutions are mutable without a note; resolution history has no actor id.
4. Role-set authorization instead of named permissions; every member reads all text and all prior versions.
5. No HTTP-level tenant-isolation or authorization tests.
6. Manual history endpoint allows arbitrary, back-dated events.
7. Cascade deletes can remove statutory records and their history.
8. Unbounded list responses.
