def simulate_staffing(*, required_agents: int, base_agents: int, absence_percent: float, productivity_multiplier: float) -> dict:
    required = max(0, int(required_agents)); base = max(0, int(base_agents))
    absence = max(0.0, min(100.0, float(absence_percent))); productivity = max(0.0, float(productivity_multiplier))
    effective = base * (1.0 - absence / 100.0) * productivity
    gap = max(0.0, required - effective)
    return {"required_agents": required, "effective_agents": round(effective, 2), "scenario_gap": round(gap, 2), "coverage_risk": gap > 0, "simulation_only": True, "automatic_schedule_change": False}
