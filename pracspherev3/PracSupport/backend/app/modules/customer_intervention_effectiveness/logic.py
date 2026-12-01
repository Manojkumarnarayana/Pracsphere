def intervention_effectiveness(*, before_health: float, after_health: float, before_adoption: float, after_adoption: float, escalation_reduction: int) -> dict:
    health_delta = float(after_health) - float(before_health); adoption_delta = float(after_adoption) - float(before_adoption); escalation_gain = max(0, int(escalation_reduction))
    score = health_delta * 0.45 + adoption_delta * 0.35 + escalation_gain * 5.0 * 0.20
    return {"effectiveness_score": round(score, 2), "health_delta": round(health_delta, 2), "adoption_delta": round(adoption_delta, 2), "effective": score > 0, "automatic_customer_contact": False}
