from __future__ import annotations
import hashlib
import json

def build_problem_evidence_manifest(*, problem_key: str, evidence_items: list[dict]) -> dict:
    payload = {"problem_key": problem_key, "evidence_items": evidence_items}
    digest = hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")
    ).hexdigest()
    return {
        **payload,
        "integrity_hash": digest,
        "tamper_evident": True,
        "automatic_problem_decision": False,
    }
