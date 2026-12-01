from __future__ import annotations

import json
import sys

from app.core.config import get_platform_settings
from app.modules.production_readiness.validation import validate_production_readiness


def main() -> int:
    settings = get_platform_settings()
    findings = validate_production_readiness(settings)
    payload = {
        "environment": settings.pracworkos_env,
        "release": settings.pracworkos_release,
        "status": "blocked" if any(item.severity == "blocker" for item in findings) else "pass",
        "findings": [
            {"code": item.code, "severity": item.severity, "message": item.message}
            for item in findings
        ],
    }
    print(json.dumps(payload, indent=2))
    return 1 if payload["status"] == "blocked" else 0


if __name__ == "__main__":
    raise SystemExit(main())
