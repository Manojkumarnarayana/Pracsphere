from __future__ import annotations

def evaluate(*, revenue_signal: float = 0, cost_signal: float = 0, invoice_overdue_signal: float = 0, rework_cost_signal: float = 0, source_verified: bool = False, stale_hours: float = 0) -> dict:
    total_cost_signal = cost_signal + rework_cost_signal
    contribution_signal = revenue_signal - total_cost_signal
    contribution_percent = 0.0 if revenue_signal <= 0 else contribution_signal / revenue_signal * 100.0
    overdue_percent = 0.0 if revenue_signal <= 0 else min(100.0, invoice_overdue_signal / revenue_signal * 100.0)
    health_score = max(0.0, min(100.0, 50.0 + contribution_percent * 0.6 - overdue_percent * 0.3 - min(stale_hours, 168) * 0.08))
    band = "STRONG" if health_score >= 75 else "HEALTHY" if health_score >= 55 else "WATCH" if health_score >= 35 else "AT_RISK"
    return {"contribution_signal": round(contribution_signal, 2), "contribution_percent": round(contribution_percent, 2), "overdue_revenue_percent": round(overdue_percent, 2), "profitability_health_score": round(health_score, 2), "classification": band, "source_verified": source_verified, "source_system_expected": "PracSync", "not_accounting_profitability": True, "automatic_customer_action": False}
