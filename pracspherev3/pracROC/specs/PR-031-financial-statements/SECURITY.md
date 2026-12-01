# PR-031-financial-statements — SECURITY.md

## 1. Purpose

Security posture of the Financial Statements module as built on 2026-10-03 and the target it must reach: authentication, tenant isolation, authorization, upload handling, sensitive data, audit, module-specific rules, threats and gaps. Consistent with root `SECURITY.md`.

---

## 2. Authentication

All 14 routes depend on `get_tenant_context`, which depends on `get_current_user` (Bearer JWT, `backend/app/api/deps.py`, `backend/app/core/security.py`). There is no anonymous route. The frontend attaches the token through `frontend/src/api/client.ts` and refreshes once on 401.

---

## 3. Tenant isolation

| Query | Scoping |
|---|---|
| List / get statement | `FinancialStatement.tenant_id == context.tenant.id` (+ id) |
| Lines, history list / create | `get_statement_or_404` (tenant + id) and then `tenant_id == context.tenant.id` on the child table |
| Line update | `FinancialStatementLine.id == line_id AND tenant_id == context.tenant.id` |
| Activity | both sides of the join filtered by tenant |
| Summary | entity, years, statements and lines each filtered by tenant |
| Create / confirm / XBRL re-link | `validate_links`: entity in tenant; FY in tenant **and** of that entity; XBRL workspace in tenant, of that entity **and** that FY |
| Import preview | no database access; only the caller's upload is parsed |

Cross-tenant ids therefore return 404 (statement, line, entity in summary) or 400 (`Invalid entity` / `Invalid financial year` / `Invalid XBRL workspace`) and never data. Child rows carry their own `tenant_id`, written from the context, never from the request body. `backend/tests/test_compliance_financial_import.py::test_summary_endpoint_reads_selected_year_and_is_tenant_scoped` asserts every compiled summary query contains `tenant_id` with the context's value; `test_confirm_rejects_an_entity_outside_the_tenant` asserts the 400.

---

## 4. Authorization matrix

| Action | As built | Target |
|---|---|---|
| List / read statements, lines, history, catalogue, activity, summary | any tenant member (any `membership_role`) or superuser | `financials.read` |
| Create / update statement, add / update line, post history | `require_admin`: `owner`, `admin`, `superuser` | `financials.manage` |
| Import preview / confirm | `require_admin` | `financials.import` |
| Set `review_status` / `approval_status` / `audit_status` | `require_admin` via `PATCH`, same user allowed | `financials.review`, `financials.approve` (different user than importer / last editor), `financials.audit` |
| Export | not built | `financials.read` + evidence log |
| Delete | not built | `financials.manage` + status guard + history |

The permission codes above are proposals; none exist in `backend/scripts/seed_permissions.py` or in the module. `require_permission` (PR-004) and `require_permission_code` (PR-047) are not used here. Superusers bypass membership platform-wide (`get_tenant_context`).

---

## 5. Sensitive data and PII

- Financial figures of client companies are commercially confidential; they are tenant-scoped but not encrypted at rest beyond the database's own controls, and there is no field-level masking.
- `financial_statement_history.notes` stores the importing user's full name in free text (`… by <full_name>`); it is visible to every tenant member through `GET …/history` and `GET …/activity`.
- Uploaded workbooks may contain more than statements (bank details, employee names in other sheets). The parser reads every sheet (up to 30) into memory for the preview's sheet list; only the selected sheet's rows are returned, and nothing is stored, but the full content transits the request.
- Error bodies echo the user's own `options` validation errors without the input (`include_input=False`) and file-name text in `related_reference_id` (truncated to 120).

---

## 6. Audit requirements

Required by platform rule 4 (audit sensitive changes): every create, import, status change, line value change, re-link and manual history post attributable to a user with timestamp. As built: three event types without actor (see [BACKEND.md](BACKEND.md) section 9). No central audit log exists in the repository. Target: `actor_user_id` on history, rows for all status fields and line edits, and emission to the platform audit log when PR-048 builds it.

---

## 7. Input validation

- Pydantic length limits on every string; UUID typing for ids; `Decimal` for amounts (no float); `limit` bounded 1–200 on `activity`; `ImportColumns` indexes ≥ 0.
- `options` is parsed with `model_validate_json`, not `eval`; unknown keys are ignored.
- Upload: at most 5 MiB + 1 byte is read (`read_upload`), then `read_workbook` rejects oversize, empty and wrong extensions; `.xlsx` is parsed with `zipfile` and `xml.etree.ElementTree`; uncompressed size capped at 60 MiB (zip-bomb guard); sheets / rows / columns capped. `ElementTree` does not resolve external entities by default. Member paths are normalised with `posixpath.normpath` and must exist in the archive; no file is written to disk.
- Not validated: `statement_type` / status values against a list; `line_code` against the catalogue; `currency`; `period_*` within the FY; `null` for status fields on `PATCH` (would hit `NOT NULL`).

---

## 8. Module-specific rules

| Rule | As built | Gap |
|---|---|---|
| Evidence immutability | Re-import refused when `APPROVED` / `AUDITED` or status outside `DRAFT` / `IMPORTED` / `REVIEW_REQUIRED`; explicit `replace_existing` required to drop lines | Lines can still be edited one by one on a signed-off statement; replaced lines are hard-deleted; the workbook is not retained |
| Human review before statutory use | Import is a two-step preview → confirm with per-row overrides; rows with errors are never stored | No reviewer identity or review timestamp is stored |
| Maker-checker | — | Same user may import and approve |
| AI-derived data | Not applicable; no AI path in this module | If PR-041 extraction feeds statements later, lines must carry `source_reference_type="AI"` and require review |
| Separation from XBRL | `xbrl_workspace_id` validated to the same entity and FY | `xbrl_fact_reference` is unvalidated text |

---

## 9. Threats and mitigations

| Threat | Mitigation as built | Residual |
|---|---|---|
| Cross-tenant read / write by id guessing | tenant filter on every query; `validate_links` | none identified |
| Privilege escalation by a `member` | `require_admin` on all writes and imports (`test_import_requires_financial_statement_admin`) | role set hard-coded; no fine-grained codes |
| Malicious workbook (zip bomb, XML bomb, path tricks) | size / uncompressed / sheet / row / column caps; stdlib XML; member existence check | `ElementTree` is not hardened against entity expansion the way `defusedxml` is; consider `defusedxml` or an explicit DTD check |
| Overwriting signed-off figures | import guard | line `PATCH` / `POST` not guarded |
| Tampering with the trail | no update / delete route for history | SQL access; no actor; cascade delete with statement |
| Silent misclassification (wrong catalogue code) | preview shows mapping, user overrides | no second-person review recorded |
| Resource exhaustion on list routes | — | no pagination (PR-057 MEDIUM findings) |
| Unhandled exception leaking | platform handler returns generic 500 | confirm race → 500 instead of 409 |

---

## 10. Security gaps

1. No permission codes; role check only; no maker-checker; no reviewer / approver identity.
2. History lacks `actor_user_id`; most sensitive mutations unrecorded.
3. Line mutations allowed on approved / audited statements.
4. Uploaded evidence not retained; replaced lines hard-deleted.
5. XML parsing with `ElementTree` rather than `defusedxml`.
6. User full name embedded in free-text history visible to all members.
7. No pagination / rate limiting on list and import routes beyond platform defaults.
