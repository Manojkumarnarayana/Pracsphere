# PR-051-release-acceptance — SPEC.md

## 1. Specification

| Field | Value |
|---|---|
| ID | PR-051 |
| Name | Release Acceptance |
| Product | PracROC |
| Status | Built as a CRUD evidence register; lifecycle, scoring, maker-checker and audit linkage Planned; batch not accepted |
| Priority | High (final enterprise acceptance batch of the feature plan) |
| Type | Governance / evidence module (no statutory logic) |
| Dependencies | PR-001 foundation, PR-002 authentication, PR-003 tenancy, PR-050 production readiness (`down_revision`); consumed by PR-052 … PR-060 hardening and the final gate |

---

## 2. Purpose

Give each tenant a durable, auditable record of whether a release candidate was accepted for a given
environment: which criteria were tested, with what outcome and evidence, who decided, under what
conditions, and how the record moved between statuses. The master plan calls this the "final
enterprise acceptance batch" and requires evidence for functional completeness, API / frontend /
backend tests, migrations, RBAC, tenant isolation, accessibility, security, observability,
backup / restore, performance, deployment and operational handover.

As built the module stores those facts when a tenant administrator enters them. It does not gather
or evaluate evidence, and it is independent of the automated gate in `scripts/audit/final_release_gate.py`,
whose report (`docs/audits/pr060-final-release-gate.md`, regenerated 2026-10-03T11:31:30Z) reads
`BLOCKED` (0 Critical / 1 High: the PR-056 `PRIVILEGED_ROUTE` finding on the owner-scoped
`notifications.py` router, an open security decision for the team; the 08:47Z run had read
`READY_FOR_SIGNOFF`). The report states that even `READY_FOR_SIGNOFF` is not production approval:
human review, UAT acceptance and operational sign-off are still required, which is what this module
is meant to record.

---

## 3. Objectives

1. Persist a tenant-scoped acceptance record per release candidate and environment with a unique
   `acceptance_code`.
2. Persist the criteria matrix, decisions and evidence references attached to that record.
3. Keep a history ledger of acceptance events for later review.
4. Expose the data over tenant-scoped REST endpoints with admin-only mutation.
5. Show the register and each record's detail in the frontend under Settings.
6. Target: enforce a status lifecycle, derive the acceptance score from required criteria, require
   a distinct approver, write audit events, and link evidence to PR-050 readiness records and the
   `docs/audits/` reports.

---

## 4. Scope

### In

- Tables `release_acceptances`, `release_acceptance_criteria`, `release_acceptance_decisions`,
  `release_acceptance_evidence`, `release_acceptance_history` (migration `0051_release_acceptance`).
- Router `backend/app/api/v1/release_acceptance.py`: 11 routes (list / create / read / patch
  acceptance; list / create criteria, decisions, evidence; tenant-wide history).
- Frontend dashboard `#release-acceptance` and details `#release-acceptance/<id>`; sidebar entry in
  the Settings group.
- Tests: model attribute tests and a static tenant-filter test.

### Out

- Executing audits, tests, backups or deployments; the module records their outcomes as text.
- Defect tracking, document storage, notifications.
- Production-readiness checks and blockers (PR-050), security events (PR-048), observability (PR-049).

---

## 5. Domain model and business rules

### 5.1 Concepts

| Concept | Table | Meaning |
|---|---|---|
| Release acceptance | `release_acceptances` | One release candidate (`release_reference`) evaluated in one `environment`, identified per tenant by `acceptance_code` |
| Criterion | `release_acceptance_criteria` | One testable statement in a `category`, `required` YES/NO, with `expected_result` / `actual_result` and references to evidence, defect, blocker, waiver and tester |
| Decision | `release_acceptance_decisions` | One sign-off act of a `decision_type` (for example `FINAL_SIGNOFF`, the value used in `test_release_acceptance_models.py`) with `decision_status`, `decision_by_reference`, `decided_at`, `comments`, `conditions` |
| Evidence | `release_acceptance_evidence` | One pointer to an artefact (`evidence_type`, `evidence_name`, `reference`, `checksum_reference`, `captured_at`, `captured_by_reference`, `metadata_json`) |
| History | `release_acceptance_history` | Tenant-wide ledger row: `event_type`, `subject_type`, `subject_reference`, `from_status`, `to_status`, `details_json` |

### 5.2 Vocabularies

The code stores these as free `String` columns with server defaults; the router uppercases incoming
values (`.upper()`) and nothing else constrains them. The lists below are the documented vocabulary
carried over from the original batch spec. Only the defaults are enforced by the schema.

- Acceptance `status` (default `DRAFT`): `DRAFT`, `IN_REVIEW`, `UAT_IN_PROGRESS`, `BLOCKED`,
  `ACCEPTED`, `REJECTED`, `RELEASED`. The dashboard colours `ACCEPTED` / `RELEASED` green,
  `BLOCKED` / `REJECTED` red, everything else blue.
- Criterion `status` (default `NOT_TESTED`): `NOT_TESTED`, `PASS`, `FAIL`, `WAIVED`, `BLOCKED`.
  The details page colours `PASS` green, `FAIL` / `BLOCKED` red, `WAIVED` gold.
- Criterion `required` (default `YES`): `YES`, `NO`.
- Decision `decision_status` (default `PENDING`): `PENDING`, `APPROVED`, `REJECTED`.
- Criterion `category` (no default; required on create): `FUNCTIONAL`, `SECURITY`, `PERFORMANCE`,
  `DATA`, `INTEGRATION`, `UX`, `COMPLIANCE`, `OPERATIONS`, `DOCUMENTATION`, `DEPLOYMENT`, `OTHER`.
- `environment`, `decision_type`, `evidence_type`: uppercased free text (tests use `PRODUCTION`,
  `FINAL_SIGNOFF`, `UAT`).

### 5.3 Rules as built

- `acceptance_code` is uppercased and unique per tenant (`uq_release_acceptance_tenant_code`);
  a duplicate returns 409 `Acceptance code already exists`.
- Every child route first loads the parent through `get_acceptance_or_404(db, tenant_id, id)`,
  so a child cannot be attached to another tenant's record.
- `acceptance_score` must be between 0 and 100 when supplied (`Field(ge=0, le=100)`).
- A history row `ACCEPTANCE_CREATED` is written on create; `ACCEPTANCE_STATUS_CHANGED` with
  `from_status` / `to_status` is written when a PATCH changes `status`.
- Child rows are immutable through the API only because no update / delete route exists.

### 5.4 Target lifecycle (not yet implemented)

```text
DRAFT ──> IN_REVIEW ──> UAT_IN_PROGRESS ──┬──> ACCEPTED ──> RELEASED
                            │             ├──> REJECTED
                            └──> BLOCKED ─┘ (back to UAT_IN_PROGRESS when blocker cleared)
```

Target guards: `ACCEPTED` requires every `required = YES` criterion to be `PASS` or `WAIVED` (with
`waiver_reference`), at least one `APPROVED` decision whose actor is not the record owner, and
`accepted_at` set by the server; `RELEASED` requires `ACCEPTED` and sets `released_at`; `BLOCKED`
requires at least one criterion with `blocker_reference`. `acceptance_score` = passed-or-waived
required criteria / required criteria × 100.

---

## 6. Architecture and flow

```text
Browser (#release-acceptance, #release-acceptance/<uuid>)
  └─ frontend/src/pages/release-acceptance/*.tsx
       └─ frontend/src/api/releaseAcceptance.ts  (axios apiClient: Bearer + X-Tenant-ID)
            └─ GET /api/v1/release-acceptance[...]
                 └─ backend/app/api/v1/release_acceptance.py
                      ├─ get_tenant_context()  → TenantContext(tenant, membership_role, user)
                      ├─ require_admin()        → owner | admin | superuser for POST / PATCH
                      ├─ get_acceptance_or_404() → tenant-scoped parent lookup
                      └─ SQLAlchemy models → PostgreSQL tables release_acceptance*
                           └─ release_acceptance_history (create / status change only)
```

There is no service or repository layer, no event bus, no worker and no object storage in this
module. The router talks to the ORM directly.

---

## 7. Data model summary

Five tables, all with `id UUID` primary key, `tenant_id UUID` FK → `tenants.id` `ondelete=CASCADE`
and `created_at` / `updated_at` from `TimestampMixin`. Child tables carry `acceptance_id` FK →
`release_acceptances.id` `ondelete=CASCADE`. History has no FK to the acceptance. Indexes exist on
every `tenant_id` and `acceptance_id`, plus migration-only indexes on the two `status` columns.
Full column tables are in `DATABASE.md`.

---

## 8. API summary

Base `/api/v1`, headers `Authorization: Bearer <jwt>` and `X-Tenant-ID: <uuid>`.

| Method | Path | Auth |
|---|---|---|
| GET | `/release-acceptance` | member |
| POST | `/release-acceptance` | admin |
| GET | `/release-acceptance/history` | member (declared before the `{acceptance_id}` routes; see `API.md` §6) |
| GET | `/release-acceptance/{acceptance_id}` | member |
| PATCH | `/release-acceptance/{acceptance_id}` | admin |
| GET / POST | `/release-acceptance/{acceptance_id}/criteria` | member / admin |
| GET / POST | `/release-acceptance/{acceptance_id}/decisions` | member / admin |
| GET / POST | `/release-acceptance/{acceptance_id}/evidence` | member / admin |

---

## 9. Frontend summary

- `ReleaseAcceptanceDashboardPage` (`#release-acceptance`): three `Statistic` cards (total,
  accepted / released, blocked), text search, antd `Table` of records with progress bar for
  `acceptance_score` and status tag; row click sets `window.location.hash`.
- `ReleaseAcceptanceDetailsPage` (`#release-acceptance/<id>`): header tags, summary
  `Descriptions`, and three tables (criteria, decisions, evidence).
- Both pages are wired to the API through `frontend/src/api/releaseAcceptance.ts`; neither uses
  `PendingScreen`. No create / edit forms, filters or history view exist.

---

## 10. Platform-rule compliance

| Rule | As built | Target |
|---|---|---|
| 1 No MCA form logic in UI | Not applicable (no statutory forms) | — |
| 2 Configurable compliance rules | Not applicable | — |
| 3 Tenant isolation | Every query filters `tenant_id == context.tenant.id`; parent lookup is tenant-scoped before child access | Add request-level cross-tenant tests |
| 4 Audit sensitive mutations | Module history on create / status change only; no actor; no central audit event | Write history for every mutation with `actor_reference = context.user.id`, `event_at`; emit `SecurityAuditEvent` |
| 5 Human review of AI data | Not applicable (no AI input) | — |
| 6 Never overwrite evidence | No update / delete route for evidence; no DB-level guard; references only | Keep evidence append-only; add checksum verification against stored documents |
| 7 Migrations | `0051_release_acceptance` creates all five tables | Reconcile status indexes with models |
| 8 Integration adapters | Not applicable | — |
| 9 Preserve versions / provenance | `captured_by_reference`, `checksum_reference`, `metadata_json` are free text | Derive actor from session; link evidence to `documents` / readiness evidence |
| 10 Maker-checker | Not enforced; same admin can create, decide and accept | Distinct approver, server-set `accepted_at`, status guards (§5.4) |
| 11 Acceptance checklist must pass | `ACCEPTANCE.md` NOT ACCEPTED; PR-060 gate report reads `BLOCKED` (1 High, 2026-10-03T11:31:30Z); no gate status is acceptance | Close the module gaps, run verification, obtain human sign-off |

---

## 11. Non-functional requirements

- Lists are unpaginated; `list_history` is capped at 500 rows; others return every tenant row.
  Target: pagination parameters consistent with `docs/api/pagination.md`.
- Search uses three `ILIKE` predicates on `acceptance_code`, `release_reference`, `summary`
  without a trigram index; acceptable at expected volumes (tens of records per tenant).
- All timestamps are `DateTime(timezone=True)`; `TimestampMixin` defaults use `datetime.utcnow`
  (naive) client-side with `now()` server defaults in the migration.
- Error bodies follow `core/exceptions.py` (`detail` + `error{code,message,request_id}`).
- Frontend must meet `DESIGN.md` and the PR-058 accessibility findings (loading / error states,
  no raw identifiers, responsive width).

---

## 12. Risks and open questions

1. A record can read `ACCEPTED` with zero criteria and zero decisions; readers may mistake the
   register for a verdict. Mitigation: lifecycle guards (§5.4) and a dashboard warning until built.
2. The tenant-wide `/history` route is now declared before `GET /release-acceptance/{acceptance_id}`
   and guarded by `backend/tests/test_route_order.py` (not executed). Open question: add a
   per-record `/release-acceptance/{acceptance_id}/history` backed by an `acceptance_id` column.
3. Actor identity is free text; sign-off cannot be attributed to an authenticated user. Open
   question: store `user_id` FKs alongside the display references, or replace them.
4. Should acceptance evidence reference `production_readiness_evidence.id` and the
   `docs/audits/*.json` report checksums, so the PR-060 gate result becomes a criterion row
   automatically? Not decided.
5. History has no `acceptance_id`; per-record timelines require parsing `subject_reference`.

---

## 13. Definition of done

- [x] Five models, migration, schemas, router, two wired pages, API client, sidebar entry exist
      (static check 2026-10-03).
- [ ] Status lifecycle guards and server-derived `acceptance_score`, `accepted_at`, `released_at`.
- [ ] Distinct-approver rule and actor provenance from `context.user`.
- [ ] History for every mutation; per-record history endpoint.
- [ ] PATCH / DELETE (or supersede) for criteria, decisions, evidence with history.
- [ ] `release_acceptance.*` permission codes in the PR-047 catalog and router guard.
- [ ] Request-level tests: 401 / 403 / 404 / 409 / 422, cross-tenant, history route response.
- [ ] Frontend forms, filters, history view, `QueryState` loading / error / empty states.
- [ ] `ACCEPTANCE.md` criteria verified and signed off by a human; PR-060 gate re-run at sign-off time.
