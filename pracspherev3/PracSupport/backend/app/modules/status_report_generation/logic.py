from __future__ import annotations

def evaluate(*, milestones_total: int = 0, milestones_on_track: int = 0, risks_open: int = 0, issues_open: int = 0, dependencies_blocked: int = 0, evidence_items: int = 0) -> dict:
    on_track_percent = 100.0 if milestones_total == 0 else min(100.0, milestones_on_track / milestones_total * 100.0)
    issue_pressure = min(100.0, risks_open * 2.0 + issues_open * 3.0 + dependencies_blocked * 8.0)
    evidence_score = min(100.0, evidence_items * 10.0)
    readiness = max(0.0, min(100.0, on_track_percent * 0.45 + (100.0 - issue_pressure) * 0.30 + evidence_score * 0.25))
    return {"report_readiness_score": round(readiness, 2), "milestone_on_track_percent": round(on_track_percent, 2), "generated_report_is_draft": True, "automatic_publication": False, "human_review_required": True, "evidence_required": True}
