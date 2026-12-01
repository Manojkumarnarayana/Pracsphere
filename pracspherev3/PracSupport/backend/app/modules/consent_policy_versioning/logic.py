import hashlib, json

def policy_hash(policy: dict) -> str:
    return hashlib.sha256(json.dumps(policy, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")).hexdigest()

def version_policy(*, policy: dict, previous_version: int, approval_state: str) -> dict:
    approved = str(approval_state).lower() == "approved"
    return {"version": max(0, int(previous_version)) + 1, "policy_hash": policy_hash(policy), "approved": approved, "effective": approved, "automatic_activation": False, "marketing_bypass_allowed": False}
