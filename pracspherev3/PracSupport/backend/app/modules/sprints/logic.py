from __future__ import annotations

def evaluate(*, planned_points: float = 0, completed_points: float = 0, committed_stories: int = 0, completed_stories: int = 0, spillover_stories: int = 0, blocked_stories: int = 0) -> dict:
    point_completion = 100.0 if planned_points <= 0 else min(100.0, completed_points / planned_points * 100.0)
    story_completion = 100.0 if committed_stories == 0 else min(100.0, completed_stories / committed_stories * 100.0)
    spillover = 0.0 if committed_stories == 0 else min(100.0, spillover_stories / committed_stories * 100.0)
    blocked = 0.0 if committed_stories == 0 else min(100.0, blocked_stories / committed_stories * 100.0)
    health = max(0.0, point_completion * 0.40 + story_completion * 0.30 + (100.0 - spillover) * 0.20 + (100.0 - blocked) * 0.10)
    classification = "HEALTHY" if health >= 80 else "WATCH" if health >= 60 else "AT_RISK" if health >= 40 else "CRITICAL"
    return {"point_completion_percent": round(point_completion, 2), "story_completion_percent": round(story_completion, 2), "spillover_percent": round(spillover, 2), "sprint_health_score": round(health, 2), "classification": classification, "automatic_sprint_close": False, "automatic_commitment_change": False, "advisory_only": True}
