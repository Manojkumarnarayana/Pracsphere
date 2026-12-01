from __future__ import annotations

def evaluate(*, submitted_count: int = 0, accepted_first_pass_count: int = 0, rejected_first_pass_count: int = 0, returned_for_rework_count: int = 0) -> dict:
    rate = 100.0 if submitted_count == 0 else min(100.0, accepted_first_pass_count / submitted_count * 100.0)
    rejection = 0.0 if submitted_count == 0 else min(100.0, rejected_first_pass_count / submitted_count * 100.0)
    rework = 0.0 if submitted_count == 0 else min(100.0, returned_for_rework_count / submitted_count * 100.0)
    return {"submitted_count":submitted_count,"first_pass_acceptance_percent":round(rate,2),"first_pass_rejection_percent":round(rejection,2),"first_pass_rework_percent":round(rework,2),"quality_attention_required":submitted_count>0 and rate<80,"analytics_advisory_only":True}
