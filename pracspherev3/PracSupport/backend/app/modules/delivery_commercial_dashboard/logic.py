from __future__ import annotations

def evaluate(*, revenue_at_risk_percent: float = 0, margin_risk_score: float = 0, overdue_invoice_percent: float = 0, effort_consumption_percent: float = 0, billing_milestone_risk_percent: float = 0, source_freshness_score: float = 100) -> dict:
    effort_overrun = max(0.0, effort_consumption_percent - 100.0)
    pressure = min(100.0, revenue_at_risk_percent * 0.30 + margin_risk_score * 0.25 + overdue_invoice_percent * 0.15 + min(effort_overrun, 100.0) * 0.10 + billing_milestone_risk_percent * 0.15 + max(0.0, 100.0 - source_freshness_score) * 0.05)
    health = max(0.0, 100.0 - pressure)
    classification = "HEALTHY" if health >= 80 else "WATCH" if health >= 60 else "AT_RISK" if health >= 40 else "CRITICAL"
    return {"delivery_commercial_health_score": round(health, 2), "commercial_pressure_score": round(pressure, 2), "classification": classification, "recommended_attention": classification in {"AT_RISK", "CRITICAL"}, "dashboard_is_advisory": True, "accounting_source": "PracSync", "automatic_financial_or_delivery_action": False}
