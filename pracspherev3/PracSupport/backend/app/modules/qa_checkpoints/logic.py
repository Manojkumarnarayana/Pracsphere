from __future__ import annotations

def evaluate(*, checkpoint_count: int = 0, passed_count: int = 0, failed_count: int = 0, blocked_count: int = 0, overdue_count: int = 0, waiver_count: int = 0) -> dict:
    pass_percent = 100.0 if checkpoint_count == 0 else min(100.0, passed_count / checkpoint_count * 100.0)
    risk = min(100.0, failed_count*15 + blocked_count*20 + overdue_count*8 + waiver_count*5)
    return {"checkpoint_count": checkpoint_count, "pass_percent": round(pass_percent,2), "checkpoint_risk_score": round(risk,2), "gate_attention_required": failed_count > 0 or blocked_count > 0 or overdue_count > 0, "ready_for_human_gate_review": checkpoint_count > 0 and passed_count == checkpoint_count and failed_count == 0 and blocked_count == 0, "automatic_checkpoint_approval": False}
