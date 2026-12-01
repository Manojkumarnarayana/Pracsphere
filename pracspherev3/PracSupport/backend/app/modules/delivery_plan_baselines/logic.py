from __future__ import annotations
import hashlib
import json

def build_plan_baseline(*, plan_key: str, baseline_payload: dict) -> dict:
    payload = {"plan_key": plan_key, "baseline": baseline_payload}
    digest = hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")
    ).hexdigest()
    return {
        **payload,
        "baseline_hash": digest,
        "tamper_evident": True,
        "automatic_baseline_activation": False,
    }
