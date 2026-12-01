from __future__ import annotations

import sys

from app.main import app
from app.core.authorization_enforcement import MODULE_PERMISSIONS


SPECIAL_MODULES = {"security"}


def api_paths() -> list[str]:
    """Every path the application serves, from its OpenAPI schema.

    ``app.routes`` cannot be used for this: with current FastAPI releases it holds lazily-included router objects
    (``_IncludedRouter``) that have no ``path``, so iterating it finds no API route and the check passes without
    checking anything (found by PAM-003). The OpenAPI schema lists the effective paths regardless of how routers
    are included. Routes hidden from the schema (``include_in_schema=False``) are not covered by this check.
    """
    return sorted(app.openapi().get("paths", {}))


def validate_route_permissions() -> list[str]:
    errors: list[str] = []
    seen: set[str] = set()

    for path in api_paths():
        parts = [part for part in path.split("/") if part]
        if len(parts) < 3 or parts[:2] != ["api", "v1"]:
            continue
        module = parts[2]
        seen.add(module)
        if module not in MODULE_PERMISSIONS and module not in SPECIAL_MODULES:
            errors.append(f"{path}: API module '{module}' has no explicit permission mapping")

    if not seen:
        errors.append("no /api/v1 routes were found; the check would pass without checking anything")
    if "finance-home" not in MODULE_PERMISSIONS:
        errors.append("finance-home permission mapping missing")
    return errors


if __name__ == "__main__":
    failures = validate_route_permissions()
    if failures:
        for failure in failures:
            print(f"ERROR: {failure}")
        sys.exit(1)
    print("Route permission coverage check passed")
