from __future__ import annotations

import asyncio

from app.core import database as database_module
from app.modules.api_contracts.async_jobs import process_async_jobs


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

    async with factory() as session:
        async with session.begin():
            result = await process_async_jobs(
                session,
                limit=50,
            )

    print("Async API jobs:", result)


if __name__ == "__main__":
    asyncio.run(main())
