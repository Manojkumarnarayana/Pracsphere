from __future__ import annotations

import hashlib
import json


def build_evidence_pack(
    *,
    decision_key: str,
    evidence_items: list[dict],
) -> dict:
    payload = {
        "decision_key": decision_key,
        "evidence_items": evidence_items,
    }

    digest = hashlib.sha256(
        json.dumps(
            payload,
            sort_keys=True,
            separators=(
                ",",
                ":",
            ),
            default=str,
        ).encode(
            "utf-8"
        )
    ).hexdigest()

    return {
        **payload,
        "integrity_hash": digest,
        "evidence_count": len(
            evidence_items
        ),
        "tamper_evident": True,
        "automatic_decision": False,
    }
