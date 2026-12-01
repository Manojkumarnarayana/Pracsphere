from __future__ import annotations

def evaluate(*, projects_total: int = 0, red_projects: int = 0, amber_projects: int = 0, slipping_milestones: int = 0, critical_dependencies: int = 0, client_escalations: int = 0) -> dict:
    denominator = max(projects_total, 1)
    score = min(100.0, red_projects / denominator * 45.0 + amber_projects / denominator * 20.0 + slipping_milestones * 3.0 + critical_dependencies * 6.0 + client_escalations * 7.0)
    classification = "STABLE" if score < 25 else "WATCH" if score < 50 else "AT_RISK" if score < 75 else "CRITICAL"
    return {"executive_attention_score": round(score, 2), "classification": classification, "digest_is_advisory": True, "automatic_project_status_change": False, "automatic_publication": False, "human_review_required": True}
