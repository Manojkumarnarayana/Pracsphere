"""gap1 P2-11: inventory of every PracSupport backend module group mounted under /api/v1, with its tier.

Walks the live router table (app/api/router.py), counts operations per module group, lists the API prefixes, and
classifies each group:
  core    - ITSM, portals and engineering cores with tested business behaviour (visible);
  later   - generated registers and unfinished modules (screens hidden; API unchanged);
  drop    - duplicates another PracSphere app's domain (hidden; listed for Sai; nothing deleted).

  cd D:\\pracspherev3-gap1\\p2-11\\PracSupport\\backend
  .\\.venv\\Scripts\\python.exe ..\\..\\docs\\gap-implementation-1\\P2-11\\tools\\module_inventory.py
writes module-inventory.csv next to this folder (docs/gap-implementation-1/P2-11/).
"""
from __future__ import annotations

import collections
import csv
import re
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[4] / "PracSupport" / "backend"
OUT = Path(__file__).resolve().parents[1] / "module-inventory.csv"
sys.path.insert(0, str(BACKEND))

CORE = {
    # ITSM
    "incidents": "Incidents/bugs/changes tickets: priority matrix, assignment rules, SLA start",
    "requests": "Service requests: catalogue approval gate, fulfilment tasks, completion",
    "catalog": "Service catalogue items (inactive refused, approval flag)",
    "approvals": "Request approvals: approver check, maker-checker",
    "sla": "SLA engine: business-time timers, at-risk, breach, escalation",
    "escalations": "Manual and SLA escalations",
    "problem": "Problems and known errors (checklist, evidence locks, KEDB)",
    "changes": "DevOps change records (checklist, maker-checker)",
    "major_incident": "Major incidents, PIRs, status updates",
    "status_page": "Public status page",
    "slo": "SLOs (status from measurements)",
    "oncall": "On-call schedules and rotations",
    "notifications": "Notification queue, dedupe, policies",
    "notification_center": "Notification inbox and preferences",
    "global_search": "Permission- and tenant-aware search",
    "knowledge_platform.articles": "Knowledge articles (employee knowledge base)",
    "implementation_briefs": "Implementation briefs (staged review)",
    # portals and agent workbench
    "customers.agent_workspace": "Agent workbench: queues, assignment, replies, relationships",
    "customers.assignment_rules": "Assignment rules (first match)",
    "customers.client_portal": "Client portal (own organisation only)",
    "customers.contacts": "Customer contacts",
    "customers.employee_portal": "Employee portal (requests, staged attachments, approvals)",
    "customers.organizations": "Customer organisations (tier drives SLA)",
    "customers.queues": "Support queues",
    # engineering
    "delivery": "Delivery work items (assignee validation, QA states)",
    "delivery.agile": "Agile boards, sprints, releases",
    "devops": "DevOps repositories, pull requests, pipelines, environments",
    "devops.artifacts": "Build artifacts",
    "devops.configuration": "Variables and secrets (encrypted)",
    "devops.runtime": "Deployments and deployment approvals",
    "devops.transport": "Git Smart HTTP, PATs",
    "dora": "DORA metrics",
    # platform
    "identity.authentication": "Sign-in, lockout, PracAuth",
    "identity.users": "Users",
    "identity.roles": "Roles",
    "identity.groups": "Groups",
    "tenancy": "Tenants and memberships",
    "app.api.v1": "Health and system",
    "api_sunset_gate": "Retired-API gate (middleware companion)",
}

DROP = re.compile(
    r"^(accounting_|advanced_gst|advanced_cpq|billing_|budget_reference|close_control|commercial|contract_|"
    r"cost_to_serve|customer_profitability|ediscovery_export|esignature|finance_posting|invoice_status|journey_attribution|"
    r"legal_discovery|margin_risk|month_end_close|profitability_merge|reconciliation_workbench|renewal_playbooks|"
    r"revenue_|saas_metrics|tally_journal_sync|usage_billing|usage_reconciliation|retention_analytics|"
    r"change_request_commercial_impact|effort_cost_signals|obligation_|recurring_obligations)"
)


def main() -> None:
    from app.api.router import api_router

    groups: dict[str, dict] = collections.defaultdict(lambda: {"ops": 0, "prefixes": set()})

    def walk(routes, prefix: str) -> None:
        for route in routes:
            if hasattr(route, "endpoint") and getattr(route, "methods", None):
                parts = route.endpoint.__module__.split(".")
                if len(parts) > 2 and parts[1] == "modules":
                    key = parts[2]
                    if key in ("customers", "devops", "delivery", "identity", "knowledge_platform") and len(parts) > 4:
                        key = f"{key}.{parts[3]}"
                else:
                    key = ".".join(parts[:3])
                groups[key]["ops"] += len(route.methods)
                groups[key]["prefixes"].add("/" + (prefix + route.path).split("/")[1])
            else:
                sub = getattr(route, "router", None) or getattr(route, "original_router", None)
                if sub is not None:
                    walk(sub.routes, prefix + (getattr(route, "prefix", "") or ""))

    walk(api_router.routes, "")

    rows = []
    for key in sorted(groups):
        if key in CORE:
            tier, reason = "core", CORE[key]
        elif DROP.match(key):
            tier, reason = "drop", "duplicates another PracSphere app's domain (finance, CRM/contracts, legal)"
        else:
            tier, reason = "later", "generated register or unfinished module; screens hidden, API unchanged"
        rows.append({"module": key, "tier": tier, "operations": groups[key]["ops"],
                     "api_prefixes": " ".join(sorted(groups[key]["prefixes"])), "reason": reason})

    with OUT.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=["module", "tier", "operations", "api_prefixes", "reason"])
        writer.writeheader()
        writer.writerows(rows)
    counts = collections.Counter(r["tier"] for r in rows)
    ops = collections.Counter()
    for r in rows:
        ops[r["tier"]] += r["operations"]
    print(f"{len(rows)} module groups, {sum(ops.values())} operations: "
          + ", ".join(f"{t} {counts[t]} groups / {ops[t]} ops" for t in ("core", "later", "drop")))


if __name__ == "__main__":
    main()
