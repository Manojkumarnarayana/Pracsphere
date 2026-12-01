from __future__ import annotations

import asyncio
import json
import sys

from sqlalchemy import text

from app.core.config import get_platform_settings
from app.core.resources import PlatformResources


CONTROL_PLANE_ALLOWLIST = {
    "users",
    "user_credentials",
    "auth_sessions",
    "devices",
    "refresh_tokens",
    "organizations",
    "organization_memberships",
    "organization_membership_roles",
    "organization_security_policies",
    "organization_entitlements",
    "organization_settings",
    "workspaces",
    "memberships",
    "permissions",
    "roles",
    "role_permissions",
    "membership_roles",
    "role_assignments",
    "record_access_restrictions",
    "teams",
    "team_memberships",
    "break_glass_activations",
    # INT-1: routes inbound events to a tenant before the tenant is known.
    "integration_tenant_routes",
}


async def main() -> int:
    settings = get_platform_settings()
    resources = PlatformResources(settings, owner=True)  # MIGRATION_DATABASE_URL: sees every organization
    try:
        async with resources.engine.connect() as connection:
            rows = (
                await connection.execute(
                    text(
                        """
                        SELECT
                            c.table_name,
                            cls.relrowsecurity,
                            cls.relforcerowsecurity,
                            EXISTS (
                                SELECT 1
                                FROM pg_policies p
                                WHERE p.schemaname = 'public'
                                  AND p.tablename = c.table_name
                                  AND p.policyname = 'tenant_isolation'
                            ) AS has_policy
                        FROM information_schema.columns c
                        JOIN pg_class cls
                          ON cls.relname = c.table_name
                        JOIN pg_namespace ns
                          ON ns.oid = cls.relnamespace
                         AND ns.nspname = 'public'
                        WHERE c.table_schema = 'public'
                          AND c.column_name = 'organization_id'
                        ORDER BY c.table_name
                        """
                    )
                )
            ).mappings().all()

        failures = []
        checked = []
        for row in rows:
            table = row["table_name"]
            if table in CONTROL_PLANE_ALLOWLIST:
                continue
            checked.append(table)
            if not (
                row["relrowsecurity"]
                and row["relforcerowsecurity"]
                and row["has_policy"]
            ):
                failures.append(table)

        print(
            json.dumps(
                {
                    "checked_tables": checked,
                    "missing_rls_or_policy": failures,
                },
                indent=2,
            )
        )
        return 1 if failures else 0
    finally:
        await resources.close()


if __name__ == "__main__":
    if sys.platform == "win32":  # async psycopg cannot run on the Proactor loop
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    raise SystemExit(asyncio.run(main()))
