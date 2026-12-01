# PR-053-integration-e2e-hardening — SECURITY.md

## 1. Purpose

PR-053 introduces no authentication path, no tenant-owned data and no new attack surface. Its security relevance is indirect: it is the batch whose report says, module by module, whether a router "is tenant-scoped". This document states precisely what that claim is based on, what it proves and does not prove, how the audit itself must be run safely, and which security gaps the batch leaves open. It stays consistent with the root `SECURITY.md`, which describes the authentication and tenant-isolation behaviour of the application.

---

## 2. Authentication

The audit runs offline as a script and performs no authentication. The audited routers authenticate with a Bearer JWT via `backend/app/api/deps.py:get_current_user`, which `backend/app/core/tenancy.py:get_tenant_context` depends on. The Playwright specs are unauthenticated; `frontend/src/routes/ProtectedRoute.tsx` therefore renders `LoginPage` for every route they visit (see [FRONTEND.md](FRONTEND.md) §4.4).

---

## 3. Tenant isolation

### 3.1 What the application does (as built)

`get_tenant_context` reads `X-Tenant-ID`, loads the tenant, verifies the caller's membership server-side (superusers bypass) and returns `TenantContext(tenant, membership_role, user, membership)`. Missing header → 400, unknown or inactive tenant → 404, non-member → 403. Routers then filter queries with `Model.tenant_id == context.tenant.id` and, in `filings.py` and `filing_references.py`, validate that linked records (`entity_id`, `financial_year_id`, workspace IDs, `filing_id`) belong to the same tenant (`validate_links()`, `get_filing_or_404()`, `get_reference_or_404()`).

### 3.2 What the audit checks

`check_backend_modules()` opens each expected router file and tests three substrings: `@router.`, `get_tenant_context`, `context.tenant.id`. A file with routes but without `get_tenant_context` is HIGH; with routes but without `context.tenant.id` is MEDIUM. The current report shows every existing router with routes carrying both markers.

### 3.3 What that does and does not prove

| Proves | Does not prove |
| --- | --- |
| The symbol `get_tenant_context` is referenced somewhere in the file | That every handler depends on it |
| The expression `context.tenant.id` appears at least once | That every `select`, `update` and `delete` is filtered by it |
| — | That cross-tenant references in request bodies are validated |
| — | That the 28 registered routers the audit does not list (`auth.py`, `tenants.py`, `company_master.py`, `directors_kmp.py`, `annual_filings.py`, `settings.py`, …) are scoped |
| — | Anything about placeholder files: `companies.py` and `directors.py` show `false/false` without a finding because they contain no `@router.` |

The sibling audits (PR-052, PR-054 … PR-057) use `scripts/audit/audit_rules.py`, which walks the syntax tree and evaluates each route; `docs/audits/README.md` documents the three sanctioned exemptions (`health.py`, `auth.py`, `tenants.py`) and the replacement control verified for each. PR-053 does not use those rules. Treat PR-053's tenant columns as an inventory hint, and the PR-052 / PR-056 reports as the tenant-isolation evidence.

---

## 4. Authorization matrix

PR-053 has no routes of its own. For the two routers behind the former HIGH findings, as built:

| Action | Required as built | Target |
| --- | --- | --- |
| Read filings, register, history, issues, references | Tenant membership (any role) | A permission code checked through `require_permission_code` (PR-047); proposed name `filings.read` (Planned; not seeded today) |
| Create / update filing, issue, resubmission, history | `require_admin(context)` — role in `{owner, admin, superuser}` | Maker-checker with separate prepare and approve permissions; proposed `filings.manage` / `filings.approve` (Planned; not seeded today) |
| Create / update filing reference and its history | `require_admin(context)` in `filing_references.py` | Same |
| Run the audit script | Anyone with a checkout and Python | Run only from CI or a reviewer's machine; commit the reports it writes |

---

## 5. Sensitive data and PII

The audit reads source files and writes two reports containing file names, route hashes, flow names and finding messages. No credentials, tokens, tenant data or personal data are read or written. The current `pr053-integration-e2e.json` contains none. The Playwright specs transmit no credentials (they never log in). If an authenticated `storageState` is added later, it must be generated at run time against a disposable test tenant and must not be committed.

---

## 6. Audit requirements

- Each run overwrites the reports; the only history is version control. Commit the regenerated reports with the code change that caused them, so the PR-060 gate's input is traceable.
- `scripts/audit/final_release_gate.py` fails closed on the PR-053 report: a malformed file becomes a synthetic CRITICAL `REPORT_PARSE` finding and a missing file makes the gate `INCOMPLETE`. Do not hand-edit the JSON to change a status; regenerate it.
- Adding a file solely to satisfy `BACKEND_MODULES` (an empty `srn.py`) changes the evidence without changing the system and must be rejected in review (SPEC §12.1 option 4).

---

## 7. Input validation

The audit takes no input (no arguments, no environment variables). Paths are derived from `__file__`. Running it from a copy outside the repository makes every path check fail and every module "missing"; that is a misleading BLOCKED report, not an exploit.

The generator's corruption scan (`^\s*/api/`, `=\s*#`, `https?:/(?!/)`) is a cheap integrity check for mangled frontend sources after generator runs; it is not a security control.

---

## 8. Module-specific rules

- **Evidence immutability** (platform rule 6) is not checked by this batch. As built, the audited `filings.py` and `filing_references.py` append `*_history` rows and refuse (409) a `PATCH` that would change or clear an already recorded `srn`, `challan_number` or `acknowledgement_number` (`EVIDENCE_FIELDS`); `filing_references.py` copies a reference's evidence onto the filing only where the filing field is empty (`mirror_evidence_to_filing()`, fixed 2026-10-03, covered by `backend/tests/test_filing_reference_evidence_immutability.py`), so a resubmission reference never overwrites the filing's recorded evidence; other fields of the main records remain editable. See PR-021 / PR-022 SECURITY.md.
- **AI human review** (rule 5) is not checked; only the existence of the four `ai_*.py` routers is.
- **Maker-checker** (rule 10) is not checked.
- **Re-running the generator** overwrites the audit runner with the embedded original; any security-relevant fix to the runner must also be applied to `scripts/P053.ps1` or the generator must be retired (`docs/audits/README.md` carries the same warning for P052 … P057).

---

## 9. Threats and mitigations

| Threat | Mitigation as built | Gap |
| --- | --- | --- |
| False assurance: a BLOCKED audit is read as "complete" because the generator printed COMPLETED | None — the runner exits 0 | Make the runner exit 1 on BLOCKED; have the generator parse `summary.status` |
| False assurance: a router without tenant filtering passes because the marker string appears once | None in PR-053 | Use `audit_rules.py` per-route evaluation |
| Evidence tampering: editing `docs/audits/*.json` to clear blockers | Gate re-reads the file, parses only; no signature | Regenerate in CI; protect `docs/audits/` by code review |
| Placeholder satisfaction: adding an empty expected file | None | Require `@router.` and registration in `router.py` for inventory credit |
| Unauthenticated Playwright run against a shared backend | Specs never log in | When auth is added, point `baseURL` at a local dev stack only |

---

## 10. Security gaps

1. Tenant-scoping evidence is substring-based and file-level (REQ-IEH-BE-005, Planned).
2. Twenty-eight registered routers (57 router modules imported in `router.py`, 29 of them audited) are outside the audited inventory, including `settings.py`, `company_master.py`, `directors_kmp.py`, `annual_filings.py` and `event_filings.py`.
3. The audit cannot fail a pipeline (exit code always 0).
4. No test proves cross-tenant denial for the filing → reference chain (REQ-IEH-TEST-005, Planned).
5. No permission codes on the audited routers; `require_admin` role check only (tracked in PR-047 and the module specs).
