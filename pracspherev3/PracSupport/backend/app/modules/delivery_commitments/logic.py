from __future__ import annotations

def evaluate(*, total_commitments: int = 0, on_track_commitments: int = 0, at_risk_commitments: int = 0, breached_commitments: int = 0, due_soon_commitments: int = 0, customer_visible_commitments: int = 0) -> dict:
    on_track_percent = 100.0 if total_commitments == 0 else min(100.0, on_track_commitments / total_commitments * 100.0)
    risk = min(100.0, (at_risk_commitments * 1.0 + breached_commitments * 2.0 + due_soon_commitments * 0.5) / max(total_commitments, 1) * 50.0 + min(25.0, customer_visible_commitments * 2.0))
    classification = "ON_TRACK" if risk < 25 else "WATCH" if risk < 50 else "AT_RISK" if risk < 75 else "BREACH_RISK"
    return {"on_track_percent": round(on_track_percent, 2), "commitment_risk_score": round(risk, 2), "classification": classification, "automatic_commitment_change": False, "automatic_sla_waiver": False, "customer_commitment_change_requires_human_approval": True, "advisory_only": True}
