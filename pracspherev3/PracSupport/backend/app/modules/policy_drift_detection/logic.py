from __future__ import annotations

import hashlib
import json


def _digest(
    payload: dict,
) -> str:
    return hashlib.sha256(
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


def detect_policy_drift(
    *,
    expected_policy: dict,
    current_policy: dict,
) -> dict:
    expected_hash = _digest(
        expected_policy
    )

    current_hash = _digest(
        current_policy
    )

    return {
        "drift_detected": (
            expected_hash
            !=
            current_hash
        ),
        "expected_hash": expected_hash,
        "current_hash": current_hash,
        "automatic_policy_restore": False,
    }
