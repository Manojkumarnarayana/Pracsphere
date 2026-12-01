from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime, timedelta

from sqlalchemy import text

from app.core import database as database_module


CRITICAL_PERMISSIONS = {
    "security.audit.read",
    "security.privacy.manage",
    "security.access-review.read",
    "documents.sensitive.read",
    "workflow.automation.manage",
    "reporting.export",
}


def resolve_session_factory():
    factory = getattr(
        database_module,
        "async_session_factory",
        None,
    ) or getattr(
        database_module,
        "session_factory",
        None,
    )

    if factory is None:
        raise RuntimeError(
            "No async session factory was found in app.core.database."
        )

    return factory


async def main() -> None:
    factory = resolve_session_factory()
    since = datetime.now(
        UTC
    ) - timedelta(
        hours=24
    )

    async with factory() as session:
        permission_rows = (
            await session.execute(
                text(
                    """
                    SELECT key
                    FROM permissions
                    WHERE key = ANY(:keys)
                    ORDER BY key
                    """
                ),
                {
                    "keys": list(
                        CRITICAL_PERMISSIONS
                    )
                },
            )
        ).scalars().all()

        session_tables = (
            await session.execute(
                text(
                    """
                    SELECT
                        relname AS table_name,
                        n_live_tup::bigint AS estimated_rows
                    FROM pg_stat_user_tables
                    WHERE relname ILIKE '%session%'
                       OR relname ILIKE '%device%'
                    ORDER BY relname
                    """
                )
            )
        ).mappings().all()

        trigger_present = bool(
            await session.scalar(
                text(
                    """
                    SELECT EXISTS (
                        SELECT 1
                        FROM pg_trigger t
                        JOIN pg_class c
                          ON c.oid = t.tgrelid
                        WHERE c.relname = 'security_audit_events'
                          AND t.tgname IN (
                              'trg_security_audit_append_only',
                              'trg_security_audit_no_truncate'
                          )
                          AND NOT t.tgisinternal
                        GROUP BY c.relname
                        HAVING count(*) = 2
                    )
                    """
                )
            )
        )

        audit_counts = (
            await session.execute(
                text(
                    """
                    SELECT
                        count(*)::bigint AS total,
                        count(*) FILTER (
                            WHERE outcome = 'DENIED'
                        )::bigint AS denied,
                        count(*) FILTER (
                            WHERE outcome = 'FAILURE'
                        )::bigint AS failed
                    FROM security_audit_events
                    WHERE occurred_at >= :since
                    """
                ),
                {"since": since},
            )
        ).mappings().one()

        open_privacy = int(
            await session.scalar(
                text(
                    """
                    SELECT count(*)
                    FROM privacy_requests
                    WHERE status IN (
                        'RECEIVED',
                        'VERIFIED',
                        'IN_REVIEW'
                    )
                    """
                )
            )
            or 0
        )

    present = set(
        permission_rows
    )

    result = {
        "critical_permissions_present": sorted(
            present
        ),
        "critical_permissions_missing": sorted(
            CRITICAL_PERMISSIONS
            - present
        ),
        "session_or_device_tables": [
            dict(item)
            for item in session_tables
        ],
        "append_only_audit_trigger_present": trigger_present,
        "audit_last_24h": dict(
            audit_counts
        ),
        "open_privacy_requests": open_privacy,
    }

    print(
        json.dumps(
            result,
            indent=2,
            default=str,
        )
    )

    if (
        result[
            "critical_permissions_missing"
        ]
        or not trigger_present
    ):
        raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(main())
