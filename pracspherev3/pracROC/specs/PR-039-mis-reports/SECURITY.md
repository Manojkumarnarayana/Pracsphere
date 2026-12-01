# PR-039-mis-reports — SECURITY.md

## 1. Purpose

This document records the security posture of **PR-039 — MIS & Reports** as built on 2026-10-03 and the target it must reach. It stays consistent with the root `SECURITY.md` (platform authentication, known gaps) and `docs/security/authorization.md`. Reporting reads data from almost every other module, so its isolation and authorization matter more than its own four tables.

---

## 2. Authentication

Every handler in `backend/app/api/v1/reports.py` depends on `get_tenant_context`, which depends on `get_current_user` (`backend/app/api/deps.py`): Bearer JWT, validated per `backend/app/core/security.py`. Missing / invalid token → 401 `unauthorized`. There are no anonymous routes in this module. The frontend attaches the token from `authStore` through the shared axios client.

---

## 3. Tenant isolation

Header `X-Tenant-ID` → `TenantContext(tenant, membership_role, user, membership)`; membership is verified server-side, a superuser bypasses it. Missing header 400, unknown / inactive tenant 404, non-member 403.

How each query is scoped (all use `context.tenant.id`):

| Query | Scope predicate(s) |
| --- | --- |
| `list_reports`, `get_report_or_404`, `update_report` | `ReportDefinition.tenant_id == tenant` |
| `list_schedules`, `list_runs` | parent via `get_report_or_404` **and** child `tenant_id == tenant` + `report_id` |
| `list_exports`, `create_export` | run looked up by `id` + `tenant_id`; exports filtered by `tenant_id` + `run_id` |
| `create_run` schedule check | `ReportSchedule.id`, `tenant_id`, `report_id` all match |
| `list_all_schedules` / `runs` / `exports` | tenant predicate on every joined table (2 or 3 predicates) |
| `engine._run_sql` | `model.tenant_id == tenant` and `outerjoin(Entity, Entity.id == model.entity_id AND Entity.tenant_id == tenant)` |
| `company_mis_rows` | `Entity.tenant_id`; `Client` join carries `Client.tenant_id`; every aggregate filters its own `tenant_id`; the DSC join filters both `dsc_entity_links` and `dsc_certificates` |
| `compliance_alerts` | `ComplianceItem.tenant_id` and `Entity.tenant_id` in the join |

Cross-tenant reference validation: `report_id` and `run_id` path parameters are always resolved with the tenant predicate (404, never 403, so existence is not leaked); `schedule_id` in a run body is validated against tenant and report. The only unscoped join is `User` for the assigned manager (`users` is not a tenant-owned table; the id comes from `entities.assigned_manager_id`, and `backend/app/api/v1/entities.py` does not validate that id against tenant membership, so a foreign user's `full_name` could appear as `manager_name`).

Tests assert tenant binding on every compiled statement for the MIS, the SQL engine and the automation listing (`tenant_bound` in `backend/tests/billing_slice_fakes.py`).

---

## 4. Authorization matrix

| Action | Required as built | Target |
| --- | --- | --- |
| List / read definitions, schedules, runs, exports (per report and tenant-wide) | tenant membership | `reports.read`; `PRIVATE` definitions visible to owner + managers only |
| Catalogue | tenant membership | `reports.read` |
| Preview (runs the engine, reads module data) | tenant membership | `reports.execute` (same as execute — today a member can preview data an admin-only execute would return) |
| Company-wise MIS | tenant membership | `reports.read` (consider `mis.read` if client-facing roles are introduced) |
| Create / update definition | `require_admin` (`owner`, `admin`, `superuser`) | `reports.manage` |
| Execute saved report | `require_admin` | `reports.execute` |
| Create schedule | `require_admin` | `reports.manage` |
| Record run / export | `require_admin` | `reports.manage` (or system actor for the scheduler) |
| Delete anything | not available | `reports.manage` with audit |

Permission codes named above are proposals; none exists in `backend/app/core/permissions.py`, `backend/app/core/rbac.py` or `backend/scripts/seed_permissions.py`. The frontend has no permission-aware UI (`frontend/src/app/permissions.ts` is a placeholder).

---

## 5. Sensitive data and PII

- The module's own tables hold no PII beyond `owner_reference` (free text that may contain a name or e-mail) and `recipient_json` (intended recipients — e-mail addresses). Both are stored in clear text and returned on every read.
- The engine and MIS surface data from other modules: company identifiers (CIN / LLPIN), director and shareholder counts (not names), filing SRNs, invoice amounts and client names. The catalogue deliberately omits personal fields (no director names, DINs, PANs, bank details, user e-mails); `test_report_engine_rejects_anything_outside_the_catalogue` includes a `password_hash` column request as a negative case.
- `error_message` fields may contain engine messages that echo a field label and the offending value; values are user-supplied filter inputs, not secrets.
- Exports: once file generation exists, export files will contain the same data as the rows; they must be stored under tenant-scoped, non-guessable keys and served through authenticated downloads (PR-013), not through a public `download_reference` URL.

---

## 6. Audit requirements

As built: runs and exports are append-only; `report_runs` records `started_at`, `completed_at`, `status`, `error_code`, `parameters_json`, but **not the acting user**. No audit event is emitted for definition or schedule create / update.

Target: every mutation and every execute / export should produce an audit record with tenant, actor (`context.user.id`), object type and id, action, changed fields and `request_id`, via the platform audit service when PR-048 delivers it. `report_runs` should gain `requested_by` (user FK) so history answers "who ran this".

---

## 7. Input validation

- Pydantic bounds on every string (lengths), `row_count >= 0`, `limit 1–5000`, `page_size 1–500`, `columns ≤ 40`, `filters ≤ 20`, `sort ≤ 5`.
- No raw SQL anywhere; filters compile to bound parameters. Filter values for `eq`, `ne`, `in`, `gte`, `lte` are coerced to the field type (text fields stay strings) and bound; the `contains` value is bound as an `ILIKE` pattern (`%value%`), where `%` and `_` act as wildcards (a broader match, not an injection).
- Search `q` on `list_reports` and the MIS is likewise an `ILIKE` parameter.
- Engine rejects unknown fields before building SQL, so a saved definition cannot name a column outside the catalogue — this is the control that keeps the engine from being an arbitrary query runner.
- JSON text columns are parsed only by `stored_query` with `json.loads`; invalid JSON becomes a 400 at execute time, not an exception.
- Not validated: membership of `visibility`, `report_type`, `cadence`, `output_format`, `export_format`, `run_source`, `status` in any allowed set; `schedule_expression` syntax; `timezone` validity; `download_reference` URL scheme.

---

## 8. Module-specific rules

- **Closed catalogue.** Adding a field to `engine.SOURCES` is a security decision: review for PII and cross-tenant reach (every column must belong to a tenant-owned model or be joined with a tenant predicate).
- **Bounded work.** Preview 100 rows, execute 5000, groups 50, MIS 5000 entities, tenant-wide lists ≤ 500 / 1000. Per-report lists and `GET /reports` are unbounded — a tenant with thousands of runs can make a heavy request.
- **No evidence overwrite.** The module never writes to `filing_records` or `documents`; future exports must create new document versions, never replace one.
- **No AI.** No human-review rule applies.
- **No statutory computation.** Health buckets are operational signals derived from PR-014 compliance items; they are not legal determinations and the UI must not label them as such.

---

## 9. Threats and mitigations

| Threat | Mitigation as built | Residual / target |
| --- | --- | --- |
| Cross-tenant read through a crafted `report_id` / `run_id` / `schedule_id` | All lookups include `tenant_id`; 404 on miss | — |
| Cross-tenant read through the engine (saved `report_scope` or filter on another tenant's data) | Catalogue whitelist; tenant predicate on model and entity join | — |
| Column enumeration / PII extraction via the builder | Only catalogue fields; no personal fields in catalogue | Keep the review rule in §8 |
| Denial of service via large reports | Row / group / entity caps; `limit + 1` fetch | Bound the four unbounded list routes; consider per-tenant rate limits on `preview` / `execute` |
| Privilege confusion (member runs expensive queries) | Execute is admin-only | Preview is member-level; align under `reports.execute` |
| Tampered history | No update / delete endpoints on runs / exports | Add DB-level protection (revoke UPDATE / DELETE for the app role) when retention policy is defined |
| Information leak through `recipient_json` / `owner_reference` | Returned only to tenant members | Mask or restrict to managers once visibility is enforced |
| Stale definition semantics (edit after runs) | `parameters_json` snapshot per run | Definition version history |

---

## 10. Security gaps

1. Role check instead of permission codes; no seeded `reports.*` permissions.
2. `visibility` not enforced; `PRIVATE` reports are tenant-wide.
3. Preview available to any member while execute requires admin — same data path.
4. No actor recorded on runs / exports; no audit events for mutations.
5. Four list routes without `limit` / `offset`.
6. Free-text enumerations accepted without validation.
7. `recipient_json` stored and echoed in clear; no masking.
8. No HTTP-level security tests (403 / 404 cross-tenant / 401) for this module; current tests call handlers directly.
