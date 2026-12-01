from __future__ import annotations

def evaluate(*, red_projects: int = 0, critical_dependencies: int = 0, resource_hotspots: int = 0, client_escalations: int = 0, scope_risks: int = 0, quality_risks: int = 0) -> dict:
    score = min(100.0, red_projects * 15.0 + critical_dependencies * 10.0 + resource_hotspots * 8.0 + client_escalations * 10.0 + scope_risks * 8.0 + quality_risks * 8.0)
    priority = "ROUTINE" if score < 25 else "ATTENTION" if score < 50 else "URGENT" if score < 75 else "EXECUTIVE"
    return {"intervention_priority_score": round(score, 2), "priority": priority, "recommendations_are_advisory": True, "automatic_intervention_execution": False, "automatic_governed_action": False, "human_approval_required": True}
