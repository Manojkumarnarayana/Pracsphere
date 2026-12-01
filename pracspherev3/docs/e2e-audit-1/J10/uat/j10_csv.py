#!/usr/bin/env python3
"""E2E audit 1, J10: write traceability.csv and defects.csv (columns of TRACEABILITY-TEMPLATE.csv / DEFECTS.csv) into
docs/e2e-audit-1/J10 of the main checkout, for J14 to merge."""
from __future__ import annotations

import csv

import j10lib as L

OUT = L.ROOT / "docs" / "e2e-audit-1" / "J10"
E = "docs/e2e-audit-1/J10/evidence/"
R10 = "Permissions by user role tenant and client assignment"
T = [
    # workflow, step, pass, status, severity, evidence, ids, defect, regression, notes
    ("W1 API route sweep", "Every operation of 31 apps as anon/no-grant/client tenant: never data", "local", "PASS", "", E + "route-sweep-summary.md", "", "", "", "2xx only on health/manifest/auth-mode/branding/meta; pracWebTools, pracSphere not swept (no OpenAPI: BLOCKED), Prac2FA/PracDevOps/pracAgentLite not run (J00)"),
    ("W1 API route sweep", "Viewer writes refused (403) except own session/notifications/MCP/stateless calculators", "local", "FAIL", "S2", E + "viewer-writes-run.txt", "", "D-J10-11", "PracVault test_viewer_is_read_only", "PracVault mapped viewer to staff; all other apps refuse; praclegal NOT TESTED (no organisation in throwaway)"),
    ("W1 API route sweep", "Retest PracVault viewer fix on throwaway built from e2e1/j10", "local", "PASS", "", E + "retest-pracvault-viewer.json", "", "D-J10-11", "", "viewer 403 read_only on create client, agent token, delete; member unaffected"),
    ("W1 API route sweep", "5xx and status-code findings", "local", "FAIL", "S3", E + "route-anomalies.md", "", "D-J10-05;D-J10-06;D-J10-09;D-J10-10", "", "Praclead revenue-intelligence 500 fixed on branch"),
    ("W2 Cross-tenant", "PracHub: firm-B reads/writes on firm-A party, service, engagement", "local", "PASS", "", E + "prachub-deep.json", "party 93a908de-7a2a-43f2-bdf7-ea594dce8390; engagement ENG-2026-0001", "", "", "45 checks; 2 answered 422 without data"),
    ("W2 Cross-tenant", "All apps refuse firm-B token with PRACAUTH_TENANT_ID set (live config)", "local", "PASS", "", E + "route-sweep-summary.md", "", "", "", ""),
    ("W2 Cross-tenant", "pracROC with empty PRACAUTH_TENANT_ID: firm-B admin provisioned as admin of firm A", "local", "FAIL", "S2", E + "pracroc-firmb-before-tenant-id.json", "", "D-J10-01", "pracROC test_production_pracauth_requires_tenant_id", "fixed for pracROC on e2e1/j10 (startup check); ~30 apps same pattern: rollout BLOCKED Sai"),
    ("W3 Per-client access", "PracGST unassigned member/viewer: list, open, PUT, search, MCP, federated search", "local", "PASS", "", E + "pracgst-client-access.json", "taxpayers 24286888-f558-4b01-b762-0a7eff5cbea6 / 7a1b5ddd-8573-47eb-ad93-f05ae72309b4", "", "", ""),
    ("W3 Per-client access", "pracworkos private / legal-confidential job visibility", "local", "NOT TESTED", "", "", "", "", "", "time; J13"),
    ("W4 Federated search", "Snippets mask identifiers; no hit from unassigned / firm-B / no-grant", "local", "PASS", "", E + "prachub-deep.json", "", "", "", ""),
    ("W5 MCP via pracMCP", "Data class, level, write, connection limits, app re-check, argument values never logged", "local", "PASS", "", E + "mcp.json", "", "", "", "upstreams needed APPROVED_MCP_UPSTREAMS"),
    ("W6 Portal feeds and service keys", "PracVault: disabled, no key, wrong scope, tenant missing/other, staff token, cross-scope purge", "local", "PASS", "", E + "service-keys-pracvault.json", "", "", "", "client-visible-only filter: J06"),
    ("W7 Client 360", "Masked identifiers; no-grant refused; firm-B 404", "local", "PASS", "", E + "prachub-deep.json", "", "", "", "per-app 'No access' panel NOT TESTED (no 360 feed offered)"),
    ("W8 Exports", "CSV formula safety (PracHub practice-dashboard export)", "local", "PASS", "", E + "prachub-deep.json", "", "", "", "partial"),
    ("W9 Sessions", "Disable user: login 401, introspect inactive, old access token valid <=10 min (by design)", "local", "PASS", "S4", E + "sessions.json", "", "D-J10-03", "", "spec 09 1.5"),
    ("W9 Sessions", "pracworkos wrapped session refresh after disable", "local", "BLOCKED", "", E + "pracworkos.json", "", "", "", "throwaway pracworkos has no default organisation (owner J13)"),
    ("W9 Sessions", "Extension sessions, desktop devices, MCP connection after disable", "local", "NOT TESTED", "", "", "", "", "", "J12 / time"),
    ("W10 Screens", "PracHub menus hidden and direct URLs refused by level", "local", "PASS", "S4", E + "screens-prachub.json", "", "D-J10-04", "", "no-grant stuck on Signing you in for 3 pages"),
    ("W10 Screens", "Screens of other apps", "local", "NOT TESTED", "", "", "", "", "", "time"),
    ("W11 PracSupport two-tenant sweep", "test_tenant_isolation_sweep + tenant scope guard enforce", "local", "PASS", "", E + "pracsupport-two-tenant-sweep.txt", "", "", "", "10 passed"),
    ("W12 pracworkos RLS", "API on runtime role: non-superuser, no BYPASSRLS", "local", "PASS", "", E + "pracworkos.json", "", "", "", "live still superuser (IDG-1-018) BLOCKED Sai"),
    ("W13 Secrets", "Evidence grep for keys, tokens, PAN, GSTIN", "local", "PASS", "", E + "secrets-grep.txt", "", "", "", "only synthetic ZZZ identifiers"),
    ("All", "Pass B (deployed)", "deployed", "NOT TESTED", "", "", "", "", "", "not approved; main not deployed"),
]
with open(OUT / "traceability.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["req_id", "requirement", "journey", "workflow", "step", "pass", "status", "severity", "evidence_path",
                "cross_app_ids", "defect_id", "regression_test", "notes"])
    for wf, step, ps, st, sev, ev, ids, d, rt, notes in T:
        w.writerow(["R10", R10, "J10", wf, step, ps, st, sev, ev, ids, d, rt, notes])

D = [
    ("D-J10-01", "W2 Cross-tenant", "pracROC (+~30 apps)", "S2", "FIXED (pracROC, branch e2e1/j10 9e2c6bd0f); rollout BLOCKED", "Sai",
     "PracAuth tenant check skipped when PRACAUTH_TENANT_ID is empty",
     "Throwaway pracROC with PRACAUTH_TENANT_ID empty: firm-B admin (app:pracroc:admin in firm B) was provisioned as admin of firm A's tenant and read its member directory. Live .env.docker files set it; new apps have no live env yet",
     "Refuse to start (or refuse tokens) in pracauth mode without PRACAUTH_TENANT_ID in every app; set it before the first deploy of PracNGO/PracTrade/PracLabour/PracIBC/PracSEBI/PracFrontDesk",
     "pracROC test_production_pracauth_requires_tenant_id; same per app", E + "pracroc-firmb-before-tenant-id.json"),
    ("D-J10-02", "Environment", "J00 env generator", "S3", "OPEN (worked around in env files)", "J14",
     "Throwaway env files did not reproduce live sign-in",
     "AUTH_MODE=local in 5 apps; no PracAuth provider in pracworkos/PracVault/PracSupport; pracfinance provider local; PRACAUTH_TENANT_ID missing in 15; pracROC PRACAUTH_APP_KEY randomised; PracTax sign-in origin = live auth.db2.in",
     "make_e2e1_stack.py: copy auth mode/provider from the live env key names, keep *_APP_KEY, set PRACAUTH_TENANT_ID and sign-in origin to the throwaway PracAuth",
     "generator check that every throwaway app accepts a throwaway PracAuth token", E + "env-changes.txt"),
    ("D-J10-11", "W1 API route sweep", "PracVault", "S2", "FIXED (branch e2e1/j10 b1158dfda), retested local", "-",
     "PracAuth viewer could create, change and delete (mapped to staff)",
     "viewer POST /api/clients 201, POST /api/me/agent-tokens 201, PATCH/DELETE documents reached the record lookup",
     "Viewer read-only in deps.get_current_user (403 read_only) except own session and /api/mcp",
     "test_viewer_is_read_only", E + "viewer-writes-pracvault.json;" + E + "retest-pracvault-viewer.json"),
    ("D-J10-05", "W1 API route sweep", "Praclead", "S3", "FIXED (branch e2e1/j10 224f7b9ae)", "-",
     "revenue-intelligence lifecycle/segments/cohorts answer 500", "NameError: func not imported in routes.py",
     "import func", "test_lifecycle_segment_cohort_routes_import_func", E + "routes-praclead.json"),
    ("D-J10-10", "W1 API route sweep", "PracAudit", "S3", "OPEN", "dev", "GET /api/analytics/audits 500 for the firm admin",
     "Empty throwaway tenant; admin opens the analytics view", "Find the exception in routers/calendar.py analytics(); answer zeros for an empty tenant",
     "API test: analytics on an empty tenant answers 200", E + "routes-pracaudit.json"),
    ("D-J10-03", "W9 Sessions", "all apps", "S4", "OPEN (proposal)", "Sai", "Disabled user's access token keeps working up to 10 minutes",
     "PracAuth disable: new login 401, introspect inactive, but PracHub accepts the old token until exp (600 s)",
     "Decide PRACAUTH_STRICT=true (live introspection) for sensitive apps", "", E + "sessions.json"),
    ("D-J10-04", "W10 Screens", "PracHub", "S4", "OPEN", "dev", "No-grant direct URL to /governance, /admin, /dashboard stays on 'Signing you in'",
     "no-grant opens /admin directly: spinner never ends (no data shown); viewer refusal text does not name the needed level",
     "Show the no-access page from the Need guard; name the level", "Playwright: no-grant direct URL ends on the no-access message", E + "screens-prachub.json"),
    ("D-J10-06", "W1 API route sweep", "Praclead", "S4", "OPEN", "dev", "UserRead 500 for an e-mail on a reserved domain (*.test)",
     "GET /api/v1/auth/me for viewer@firm-a.e2e1.test", "Do not validate stored e-mails on output (str) or allow test domains", "", E + "routes-praclead.json"),
    ("D-J10-07", "W1 API route sweep", "pracworkos", "S4", "OPEN", "dev", "Anonymous /api/v1/production-readiness/status shows environment, health and metrics",
     "GET without token answers 200 with request metrics", "Require a token or limit to loopback", "", E + "routes-pracworkos.json"),
    ("D-J10-08", "W1 API route sweep", "pracBrowser", "S4", "OPEN", "dev", "Anonymous POST /api/desktop/pairings creates pairing codes, no rate limit seen",
     "Repeated anonymous POST returns new pairing codes", "Rate-limit pairing creation per IP", "", E + "routes-pracbrowser.json"),
    ("D-J10-09", "W1 API route sweep", "PracSync", "S4", "OPEN", "dev", "503 for 'Select a company first' on 41 routes",
     "Admin without a selected company", "Answer 409/422 with the same message", "", E + "routes-pracsync.json"),
]
with open(OUT / "defects.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["defect_id", "journey", "workflow", "app", "severity", "status", "owner", "pass", "summary",
                "failure_scenario", "proposed_correction", "regression_test", "evidence_path"])
    for d in D:
        did, wf, app, sev, st, own, summ, fs, pc, rt, ev = d
        w.writerow([did, "J10", wf, app, sev, st, own, "local", summ, fs, pc, rt, ev])
print(len(T), "traceability rows,", len(D), "defects")
