from __future__ import annotations


SEVERITY = {"low": 1, "medium": 2, "high": 3, "critical": 4}


def evaluate(*, severity: str = "medium", days_open: int = 0, blocked: bool = False, client_impact: bool = False, delivery_impact: bool = False, owner_present: bool = True) -> dict:
    weight = SEVERITY.get(severity.lower(), 2)
    score = min(100, weight * 18 + min(days_open, 30) * 1.2 + (18 if blocked else 0) + (15 if client_impact else 0) + (12 if delivery_impact else 0) + (10 if not owner_present else 0))
    classification = "CRITICAL" if score >= 80 else "HIGH" if score >= 60 else "MEDIUM" if score >= 35 else "LOW"
    return {
        "issue_attention_score": round(score, 2),
        "classification": classification,
        "escalation_recommended": classification in {"HIGH", "CRITICAL"},
        "automatic_escalation": False,
        "automatic_issue_closure": False,
    }
