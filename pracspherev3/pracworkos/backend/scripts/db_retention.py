from __future__ import annotations

import argparse
import asyncio
from datetime import UTC, datetime, timedelta

from app.core import database as database_module
from app.modules.files_documents import retention_integration as _document_retention  # noqa: F401
from app.modules.database_platform.retention import (
    retention_policy_registry,
    run_retention_policy,
)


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


async def run(
    *,
    policy: str,
    days: int,
    apply: bool,
    batch_size: int,
) -> None:
    definition = retention_policy_registry.get(
        policy
    )

    if definition is None:
        known = ", ".join(
            item.key
            for item in retention_policy_registry.all()
        )
        raise SystemExit(
            f"Unknown policy: {policy}. "
            f"Known policies: {known}"
        )

    cutoff = datetime.now(UTC) - timedelta(
        days=days
    )

    factory = resolve_session_factory()

    async with factory() as session:
        async with session.begin():
            result = await run_retention_policy(
                session,
                policy_key=policy,
                cutoff=cutoff,
                dry_run=not apply,
                batch_size=batch_size,
            )

    print(
        f"Retention {result.status}: "
        f"{result.operation_key}; "
        f"mode={result.mode}; "
        f"rows={result.rows_affected}"
    )

    if result.status == "FAILED":
        raise SystemExit(1)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--policy",
        default="api.idempotency.expired",
    )
    parser.add_argument(
        "--days",
        type=int,
        default=1,
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=5000,
    )
    parser.add_argument(
        "--apply",
        action="store_true",
    )
    args = parser.parse_args()

    if args.days < 0:
        raise SystemExit(
            "--days must be non-negative"
        )

    asyncio.run(
        run(
            policy=args.policy,
            days=args.days,
            apply=args.apply,
            batch_size=args.batch_size,
        )
    )


if __name__ == "__main__":
    main()

