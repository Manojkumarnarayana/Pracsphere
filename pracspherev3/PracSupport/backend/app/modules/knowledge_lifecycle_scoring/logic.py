def lifecycle_score(*, freshness_score: float, ownership_score: float, usage_score: float, quality_score: float) -> dict:
    vals = [max(0.0, min(100.0, float(x))) for x in [freshness_score, ownership_score, usage_score, quality_score]]
    score = vals[0]*0.30 + vals[1]*0.25 + vals[2]*0.15 + vals[3]*0.30
    return {"lifecycle_score": round(score, 2), "classification": "HEALTHY" if score >= 75 else ("REVIEW" if score >= 50 else "AT_RISK"), "automatic_publish": False, "automatic_unpublish": False}
