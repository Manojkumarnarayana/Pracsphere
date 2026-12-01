from __future__ import annotations

def evaluate(*, total_features: int = 0, completed_features: int = 0, blocked_features: int = 0, overdue_features: int = 0, story_points_total: float = 0, story_points_done: float = 0) -> dict:
    feature_completion = 100.0 if total_features == 0 else min(100.0, completed_features / total_features * 100.0)
    point_completion = 100.0 if story_points_total <= 0 else min(100.0, story_points_done / story_points_total * 100.0)
    denominator = max(total_features, 1)
    flow_risk = min(100.0, (blocked_features * 1.5 + overdue_features) / denominator * 100.0)
    health = max(0.0, 100.0 - (100.0 - feature_completion) * 0.35 - (100.0 - point_completion) * 0.35 - flow_risk * 0.30)
    classification = "ON_TRACK" if health >= 80 else "WATCH" if health >= 60 else "AT_RISK" if health >= 40 else "CRITICAL"
    return {"feature_completion_percent": round(feature_completion, 2), "story_point_completion_percent": round(point_completion, 2), "epic_health_score": round(health, 2), "classification": classification, "automatic_scope_change": False, "automatic_priority_change": False, "advisory_only": True}
