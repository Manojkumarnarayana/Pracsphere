import hashlib
import hmac
import json

def canonical_payload(manifest: dict) -> bytes:
    unsigned = {key: value for key, value in manifest.items() if key != "signature"}
    return json.dumps(unsigned, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")

def sign_manifest(manifest: dict, secret: str) -> str:
    return hmac.new(secret.encode("utf-8"), canonical_payload(manifest), hashlib.sha256).hexdigest()

def verify_manifest(manifest: dict, secret: str) -> bool:
    return hmac.compare_digest(str(manifest.get("signature", "")), sign_manifest(manifest, secret))
