# Roadmap

This document records what has been delivered in the PracROC repository, what is pending before any release, and a
recommended sequence of milestones for turning the placeholder engines into working ones. It is for the people who
decide what to build next and for anyone asked "when will X work?". It contains **no dates and no commitments**:
the "next milestones" section is a sequenced recommendation derived from the master plan's build order (section 4
of `PracROC Project Structure and Implementation Batches.md`) and from the gaps found in the working tree on
2026-10-03. Statuses quoted from audit reports are the values in the working-tree copies of `docs/audits/` read on
that date; the reports are regenerated when an audit runs, so re-read the header before quoting one.

## 1. Delivered

### 1.1 Feature batches PR-001 to PR-051: data-model, CRUD and UI foundations

All fifty-one feature batches exist in the repository in the same shape:

- one Alembic revision per batch (`0002_authentication` to `0051_release_acceptance`), plus nine `0052_*` module
  revisions from the mock-screen alignment pass merged by `0053_mockscreen_merge`;
- one SQLAlchemy model file per table (197 real tables) with `tenant_id` on every tenant-owned table and a
  per-module `*_history` table for significant changes;
- a FastAPI router per module registered in `backend/app/api/router.py` (58 routers, about 600 route declarations)
  that lists, creates, reads and updates the module's rows, writes its history rows, and resolves
  `TenantContext` on every tenant route;
- Pydantic schemas per module and a TypeScript API client per module (`frontend/src/api/*.ts`, 55 files);
- dashboard and details pages per module wired through TanStack Query (126 of 150 page components), with
  the remaining 24 specialised screens rendering the honest `PendingScreen` placeholder;
- model-level tests per module and several tenant-isolation tests (108 test files, about 640 test functions, not
  executed in this review).

Logic beyond CRUD exists in a few places and should be treated as the seeds of the engines rather than the
engines themselves: document object storage with immutable keys (`backend/app/services/documents/storage.py`),
template merge fields and rendering, financial statement import (xlsx / csv with preview / confirm), XBRL
structural validation, the whitelisted report engine and company-wise MIS, company-master MCA comparison and
review, the required-field validator for form instances, default checklists on workspace creation, and the
server-side notification service. The per-batch picture is in [feature-matrix.md](feature-matrix.md).

### 1.2 Design system and application shell

- `DESIGN.md` defines tokens, status tones, typography, component anatomy and page skeletons derived from the 101
  approved mock screens in `specs/mockscreens/` (24 module folders) and their prompts.
- `frontend/src/styles/global.css` (`--pr-*` tokens, `pr-*` classes) and `frontend/src/app/theme.ts` (Ant Design
  theme) implement them; shared primitives live in `frontend/src/components/ui/` (`Page`, `StatCard`,
  `SectionCard`, `StatusTag`, `FilterBar`, `KeyValueGrid`, `ActivityList`, `DonutChart`, `MiniCalendar`,
  `QueryState`, `PendingScreen`, `Avatar`).
- The shell (`AppLayout` with `Sidebar`, `Topbar`, `CommandPalette`; `AuthLayout`) and the shell screens (login,
  forgot / reset password, select organisation, user profile, global search, notifications) are wired. Hash
  routing in `frontend/src/App.tsx` covers 99 static and 49 pattern routes; the sidebar in
  `frontend/src/app/navigation.ts` lists every module.

### 1.3 Security hardening recorded in CHANGELOG.md (Unreleased)

Start-up refusal on weak or default configuration; access-token claim checks; login and password-reset
throttling; refresh refusal for deactivated users; `require_permission` evaluating only the caller's membership;
RBAC catalogue and `system_defined` restricted to platform administrators; owner protection; actor fields stamped
from the session; explicit CORS lists and security headers; API docs served only locally; loopback-only compose
ports; and a release gate that fails closed. `SECURITY.md` is the maintained statement of this behaviour.

### 1.4 Hardening batches PR-052 to PR-060: source-level audits

| Batch | Report | Status (working tree, read 2026-10-03) |
| --- | --- | --- |
| PR-052 Enterprise audit | `docs/audits/pr052-enterprise-audit.md` | BASELINE_PASS: 0 critical, 0 high, 2 medium, 0 low, 3 info |
| PR-053 Integration / e2e | `docs/audits/pr053-integration-e2e.md` | PASS_WITH_REVIEW: 10 of 10 flows PASS, no findings (previously BLOCKED on 4 high; see 2.1) |
| PR-054 API contract | `docs/audits/pr054-api-contract-validation.md` | PASS_WITH_REVIEW: 23 medium, 27 low, 3 info (re-run 11:31Z) |
| PR-055 Database integrity | `docs/audits/pr055-database-integrity.md` | PASS_WITH_REVIEW: 12 medium, 33 low |
| PR-056 Security / auth | `docs/audits/pr056-security-auth-hardening.md` | BLOCKED: 1 high, 7 low, 55 info (re-run 11:31Z; see 2.1) |
| PR-057 Performance / query | `docs/audits/pr057-performance-query-hardening.md` | PASS_WITH_REVIEW: 94 medium, 40 low (re-run 11:31Z) |
| PR-058 Frontend UX / accessibility | `docs/audits/pr058-frontend-ux-accessibility.md` | PASS_WITH_REVIEW: 177 low (re-run 2026-10-03T09:57Z; counted by the 11:31Z gate) |
| PR-059 Resilience / backup / DR | `docs/audits/pr059-resilience-backup-dr.md` | PASS_WITH_REVIEW: 1 low |
| PR-060 Final release gate | `docs/audits/pr060-final-release-gate.md` | BLOCKED: 0 critical, 1 high, 131 medium, 285 low, 61 info (re-run 11:31Z; see 2.1) |

Each audit reads the source tree with the shared syntax-tree rules in `scripts/audit/audit_rules.py`; runbooks
for backup / restore, disaster recovery and dependency failure are in `docs/runbooks/`, and the human sign-off
list is `docs/release/PRODUCTION_SIGNOFF_CHECKLIST.md`. An audit result is evidence of source review, not proof of
production readiness. **No batch has an accepted `ACCEPTANCE.md`.**

## 2. Pending before any release

### 2.1 The release gate: BLOCKED again on one PR-056 finding

The gate re-run at 2026-10-03T11:31Z (working tree, not yet committed) reads **BLOCKED**: 0 critical, 1 high,
131 medium, 285 low, 61 info. The single HIGH comes from the PR-056 re-run: `PRIVILEGED_ROUTE` on
`backend/app/api/v1/notifications.py`, "Mutating API module has no obvious authorization guard marker." The
router was rewritten on 2026-10-03; its mutating routes (`POST /notifications/read-all`, `/read`,
`/{notification_id}/read`, `/{notification_id}/unread`) only mark the caller's own notifications, and every query
starts from `own_notifications(context)`, which scopes rows to `context.tenant.id` and `context.user.id`. An admin
guard would therefore be wrong for these routes, but the audit's text-marker rule (`guard_markers` in
`scripts/audit/security_auth_audit.py`) cannot see owner scoping. How to resolve it (an audited owner-scoped
exemption, or another control) is a security decision awaiting the team's review; it is open, not fixed.

#### Earlier on 2026-10-03: from BLOCKED to READY_FOR_SIGNOFF

The previously committed PR-053 report carried four HIGH findings into the PR-060 gate, which was therefore
BLOCKED:

| Finding | Category | What it actually meant |
| --- | --- | --- |
| Critical backend API module missing: `filing_register.py` | BACKEND_MODULE | The filing register is implemented in `filings.py` (`GET /filings/register` and the `filing_register` table) |
| Critical backend API module missing: `srn.py` | BACKEND_MODULE | SRN / challan / acknowledgement handling is implemented in `filing_references.py` |
| Flow incomplete: Compliance → Filing → Filing Register | FLOW_INTEGRATION | Consequence of the first finding |
| Flow incomplete: Filing → SRN → DSC | FLOW_INTEGRATION | Consequence of the second finding |

In the working tree reviewed, `scripts/audit/integration_e2e_audit.py` now lists `filings.py` and
`filing_references.py` in `BACKEND_MODULES` (with a comment that the register and SRN routes live there), and the
PR-053 and PR-060 reports were regenerated on 2026-10-03 (both generated 08:47Z): PR-053 PASS_WITH_REVIEW with all
ten flows PASS and 0 findings, and the gate READY_FOR_SIGNOFF with 0 critical and 0 high (superseded by the 11:31Z
BLOCKED result above). The flow map was corrected
at the same time: "Compliance → Filing → Filing Register" now requires `compliance.py` and `filings.py`, and
"Filing → SRN → DSC" requires `filings.py`, `filing_references.py` and `dsc.py`. The four findings above are
therefore history, not open gaps; the regenerated report files are still working-tree changes until committed.

What remains open around the gate:

- The PR-056 `notifications.py` HIGH finding above needs a reviewed resolution before the gate can pass again.
- Even READY_FOR_SIGNOFF is, by the report's own decision rule, not production approval: human review, UAT acceptance,
  backup / restore evidence and operational sign-off are still required (`docs/release/PRODUCTION_SIGNOFF_CHECKLIST.md`).
- The PR-053 check is a file-existence and route check. `BACKEND_MODULES` still counts the two-line placeholders
  `companies.py` and `directors.py` as present, so it is a weak signal in both directions.
- The gate's migration check reports `0051_release_acceptance -> 0050_prod_readiness` as the latest chain, while
  the actual head is `0053_mockscreen_merge`; the check should follow the real head.

### 2.2 Known gaps recorded in SECURITY.md

1. Password-reset links are never delivered: `POST /auth/password-reset/confirm` exists, but the request endpoint
   stores only the token hash and there is no email adapter. Invitation acceptance is not implemented.
2. Task review / approval status can be set by any tenant member; there is no reviewer / approver role or
   self-approval check.
3. Free-text `*_reference` actor fields (security events, release acceptance, AI review) are still supplied by the
   client.
4. The frontend keeps tokens in browser storage (`localStorage` or `sessionStorage`), readable by script in the page.

To these the static review adds: the login / reset throttle counters are in process memory (move to Redis before
running more than one worker), and permission codes are computed but not enforced by any router.

### 2.3 Medium-severity backlog from the audits

131 medium findings in the 11:31Z gate, dominated by PR-057 (94: unbounded list queries, missing pagination and
frontend fetch density), PR-054 (23: response-model gaps and mutating routes without an authorization marker),
PR-055 (12: foreign-key and index policy) and PR-052 (2). They do not block the
gate by themselves but each spec's `README.md` "Known Gaps" and `CHECKLIST.md` carries its share.

## 3. Next milestones (sequenced recommendation, not a commitment)

The order follows the master plan's dependency chain: nothing downstream of the compliance engine can be made
real until rules produce items, and nothing downstream of the form engine can be made real until a definition
renders. Each milestone names the concrete gap it closes and the evidence that would show it is done.

### M0. Confirm the gate and close the security gaps

- Commit the regenerated audit reports (section 2.1), fix the gate's migration-head check and tighten the PR-053
  module check so placeholders do not count as present; re-run PR-052 to PR-060.
- Resolve the PR-056 `notifications.py` HIGH finding through the team's security review (section 2.1).
- Deliver password-reset links (an email adapter for the existing request / confirm endpoints) and implement
  invitation acceptance end to end (`auth.py`, `access.py`, `auth/ResetPasswordPage`, `settings/InviteUsersPage`).
- Replace client-supplied `*_reference` actor fields with session-stamped user IDs.
- Move throttle counters to Redis (`backend/app/core/rate_limit.py`, `core/redis.py` is a placeholder).
- Evidence: committed gate report not BLOCKED after the tightened checks; `SECURITY.md` known-gaps list shortened;
  tests for each flow.

### M1. Enforce permissions and maker-checker

- Make routers depend on `require_permission_code` (PR-047) or `require_permission` (PR-004) instead of the local
  `require_admin` tier check in 41 routers; seed codes via `backend/scripts/seed_permissions.py`; add a
  permission-aware UI helper (`frontend/src/app/permissions.ts` is a placeholder) so `member`-tier makers can
  prepare drafts and the sidebar reflects access.
- Add reviewer / approver semantics to `work_tasks`: a role or permission, a self-approval refusal, and a link
  that blocks a filing from leaving `DRAFT` until an `APPROVED` `task_approvals` row exists.
- Evidence: `test_privileged_route_guards.py` extended per module; a maker cannot approve their own task.

### M2. Central audit service

- Implement `backend/app/audit/service.py` and route every module's history write through it, keeping the
  existing `*_history` tables as module views; add actor, IP and request ID consistently.
- Evidence: PR-048 spec `Built` for audit trail; one query answers "who changed X".

### M3. Compliance rule engine (PR-014) and calendar dispatch (PR-015)

- Add rule versioning (`compliance_rules` has only `is_active`), an applicability evaluator over
  `compliance_rule_applicability`, and a due-date evaluator over `due_date_basis` / `due_offset_days` that creates
  `compliance_items` for an entity and financial year; populate `compliance-rules/` with the first rule set
  (the `annual-filing`, `company`, `directors`, `event-based`, `llp` and `share-capital` folders exist and hold only
  `.gitkeep`).
- Add the first worker (`backend/app/workers/*` are placeholders) to materialise calendar events and reminder
  history and to call `create_notification()`; DSC expiry alerts ride on the same worker.
- Evidence: creating an entity yields its applicable items with derived due dates; `docs/testing/compliance-tests.md`
  pattern applied to versioned rules.

### M4. Form engine (PR-017) and validation (PR-018)

- Author the first real `form-definitions/**/definition.json` files (AOC-4, MGT-7, DIR-12, PAS-3 are the highest
  value) and an importer (`backend/scripts/import_forms.py` is a placeholder) into `mca_form_versions` /
  `mca_form_fields` / attachment and signatory rules; render `FormPreparationPage` from the definition.
- Agree a grammar for `expression_json` and evaluate cross-field, entity, DIN, capital, date, attachment and
  signatory rules in `validate_form_instance`; wire fee rules.
- Evidence: a DIR-12 instance prepared from the entity master, validated with more than required-field checks,
  matching mock `specs/mockscreens/06-mca-roc/6.5 mca-form-preparation-dir-12.png`.

### M5. Close the filing loop (PR-019 to PR-023, PR-026)

- Advance workspace statuses from filing records and references; derive `renewal_status` from `valid_to` for DSCs;
  create register entries from events (director appointment, allotment, charge) instead of by hand. The screens in
  this area (`#filings/resubmissions`, `#dsc/register`, `#dsc/usage-history`, `#registers/mgt-1`, `#registers/mbp-1`,
  `#registers/chg-7`, `#mca`) are already wired to the API; what they lack is the automation behind them.
- Add the charge model and CHG-1 / CHG-4 workflow; today `charges.py` is a placeholder and no table exists.
- Evidence: UC-02, UC-03, UC-04, UC-07 and UC-09 in [use-cases.md](use-cases.md) move from Partial to Built.

### M6. Secretarial depth (PR-024, PR-025, PR-028)

- Notice and agenda generation from `document_templates`; quorum and attendance rules; `filing_required`
  resolutions opening an MGT-14 event workspace; certificate numbering and PDF; wire the
  `PendingScreen` pages `#templates` and `#templates/editor` (`#meetings/board` and `#meetings/agm` are wired).

### M7. Integration adapters (PR-033, PR-046, PR-037)

- Implement the MCA interface named in the master plan (`get_company_master()`, `get_din_status()`,
  `get_srn_status()`, ...) under `backend/app/integrations/mca/` feeding `mca_snapshots` and
  `company_mca_sync_states`; an email provider behind `integrations/` for communications and reminders; keep
  routers consuming snapshots, never the portal.
- Evidence: the company-master comparison screen shows a fetched snapshot; a reminder email is sent from a
  worker.

### M8. Client portal (PR-040)

- Portal authentication (separate token type and layout; `ClientPortalLayout.tsx` is a placeholder), a
  portal-scoped API over `client_portal_entity_access` and `client_portal_document_shares`, client upload against
  `document_requests`, draft approval, evidence download.
- Evidence: UC-11 end to end without email.

### M9. AI adapters (PR-041 to PR-044)

- A provider adapter under `backend/app/ai/` (placeholder today) that fills `ai_extraction_fields`,
  `ai_form_check_issues` and `ai_drafting_versions`, keeping every existing review field; an "apply accepted
  values" action that writes to the master only from accepted rows.

### M10. XBRL, financials, reports (PR-030, PR-031, PR-039)

- Taxonomy loading and instance XML generation; depreciation for fixed assets; executing report schedules and
  exports; wire the `PendingScreen` pages `#financial-statements/import`, `#fixed-assets/register`,
  `#reports/builder` and `#reports/company-mis`.

### M11. Operations and release

- Metrics exporter and tracing behind `observability_*`; CI that runs the checks (`.github/workflows/*` are manual
  placeholders); a frontend Dockerfile; backup and restore evidence per `docs/runbooks/BACKUP_RESTORE.md`; then the
  human sign-off in `docs/release/PRODUCTION_SIGNOFF_CHECKLIST.md` and the first accepted `ACCEPTANCE.md`.

## 4. How to keep this document honest

- Change a row in [feature-matrix.md](feature-matrix.md) when a batch's engine, screen or test state changes, and
  update the corresponding spec `README.md` status table in the same change.
- Quote audit statuses only from the report headers in `docs/audits/`, and say whether the report is committed.
- Do not add dates here. If the team adopts a plan with dates, keep it in the team's planning tool and link to it.

## Related

- [feature-matrix.md](feature-matrix.md), [use-cases.md](use-cases.md), [product-vision.md](product-vision.md),
  [product-principles.md](product-principles.md)
- [../audits/README.md](../audits/README.md), [../release/PRODUCTION_SIGNOFF_CHECKLIST.md](../release/PRODUCTION_SIGNOFF_CHECKLIST.md),
  [../operations/runbooks.md](../operations/runbooks.md), [../testing/strategy.md](../testing/strategy.md)
- [../architecture/compliance-engine.md](../architecture/compliance-engine.md), [../architecture/form-engine.md](../architecture/form-engine.md),
  [../architecture/workflow-engine.md](../architecture/workflow-engine.md), [../architecture/integration-layer.md](../architecture/integration-layer.md)
- [../../SECURITY.md](../../SECURITY.md), [../../CHANGELOG.md](../../CHANGELOG.md), [../../README.MD](../../README.MD)
- Specs: [../../specs/PR-053-integration-e2e-hardening/README.md](../../specs/PR-053-integration-e2e-hardening/README.md),
  [../../specs/PR-060-final-release-gate/README.md](../../specs/PR-060-final-release-gate/README.md),
  [../../specs/PR-014-compliance-engine/README.md](../../specs/PR-014-compliance-engine/README.md),
  [../../specs/PR-017-mca-form-engine/README.md](../../specs/PR-017-mca-form-engine/README.md)
- Master plan: `PracROC Project Structure and Implementation Batches.md`, section 4 (build order) and section 7
  (completion standard)

_Last reviewed: 2026-10-03 (static review of the working tree)._
