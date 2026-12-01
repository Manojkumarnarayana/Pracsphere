from __future__ import annotations

def score_root_cause_hypotheses(*, hypotheses: list[dict]) -> dict:
    scored = []
    for item in hypotheses:
        evidence = max(0.0, min(100.0, float(item.get("evidence_score", 0.0))))
        temporal = max(0.0, min(100.0, float(item.get("temporal_score", 0.0))))
        topology = max(0.0, min(100.0, float(item.get("topology_score", 0.0))))
        reproduction = max(0.0, min(100.0, float(item.get("reproduction_score", 0.0))))
        score = evidence * 0.35 + temporal * 0.20 + topology * 0.20 + reproduction * 0.25
        scored.append({"hypothesis_key": item.get("hypothesis_key"), "score": round(score, 2)})
    scored.sort(key=lambda row: -row["score"])
    return {
        "hypotheses": scored,
        "automatic_root_cause_assignment": False,
        "human_validation_required": bool(scored),
    }
