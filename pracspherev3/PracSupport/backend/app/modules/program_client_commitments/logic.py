from __future__ import annotations

def evaluate(*, commitment_count: int = 0, fulfilled_count: int = 0, due_soon_count: int = 0, overdue_count: int = 0, at_risk_count: int = 0, escalated_count: int = 0) -> dict:
    denominator = max(commitment_count, 1)
    fulfilment = min(100.0, fulfilled_count / denominator * 100.0)
    risk = min(100.0, (overdue_count * 1.5 + at_risk_count + escalated_count * 1.5) / denominator * 100.0 + min(20.0, due_soon_count * 2.0))
    return {"commitment_fulfilment_percent": round(fulfilment, 2), "client_commitment_risk_score": round(risk, 2), "automatic_commitment_change": False, "automatic_client_communication": False, "advisory_only": True}
