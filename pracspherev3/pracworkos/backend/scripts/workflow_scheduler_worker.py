"""Process one bounded scheduled-workflow batch, organization by organization.

    cd backend; $env:PYTHONPATH="."; .venv/Scripts/python scripts/workflow_scheduler_worker.py

Connects with DATABASE_URL (the non-superuser runtime role in a hardened deployment); scheduled
jobs are tenant-scoped, so they run per organization with the RLS GUC bound.
"""

from __future__ import annotations

import asyncio
import sys

from app.core.config import get_platform_settings
from app.core.resources import PlatformResources
from app.modules.event_workflows import consumers as _consumers  # noqa: F401
from app.modules.reporting_analytics import integrations as _reporting_integrations  # noqa: F401
from app.modules.event_workflows.scheduler import (
    process_scheduled_jobs_all_tenants,
)


async def main() -> None:
    resources = PlatformResources(get_platform_settings())
    try:
        async with resources.session_factory() as session:
            async with session.begin():
                result = await process_scheduled_jobs_all_tenants(session, limit_per_tenant=100)
    finally:
        await resources.close()

    print("Scheduler batch:", result)


if __name__ == "__main__":
    if sys.platform == "win32":  # async psycopg cannot run on the Proactor loop
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(main())
