from __future__ import annotations

import asyncio
import sys
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

from app.core.config import get_platform_settings
from app.core.database import Base
from app.modules.global_productivity import models as global_productivity_models  # noqa: F401
from app.modules.identity_access import auth_models as identity_auth_models  # noqa: F401
from app.modules.identity_access import models as identity_access_models  # noqa: F401
from app.modules.office_core import models as office_core_models  # noqa: F401
from app.modules.office_operations import models as office_operations_models  # noqa: F401
from app.modules.office_library import models as office_library_models  # noqa: F401
from app.modules.office_advanced import models as office_advanced_models  # noqa: F401
from app.modules.personal_core import models as personal_core_models  # noqa: F401
from app.modules.personal_planning import models as personal_planning_models  # noqa: F401
from app.modules.personal_extended import models as personal_extended_models  # noqa: F401
from app.modules.personal_library import models as personal_library_models  # noqa: F401
from app.modules.health_medical import models as health_medical_models  # noqa: F401
from app.modules.finance_workspace import models as finance_workspace_models  # noqa: F401
from app.modules.banking_workspace import models as banking_workspace_models  # noqa: F401
from app.modules.legal_compliance import models as legal_compliance_models  # noqa: F401
from app.modules.family_workspace import models as family_workspace_models  # noqa: F401
from app.modules.assets_property import models as assets_property_models  # noqa: F401
from app.modules.learning_workspace import models as learning_workspace_models  # noqa: F401
from app.modules.travel_workspace import models as travel_workspace_models  # noqa: F401
from app.modules.relationships import models as relationship_models  # noqa: F401
from app.modules.search_discovery import models as search_discovery_models  # noqa: F401
from app.modules.event_workflows import models as event_workflow_models  # noqa: F401
from app.modules.reporting_analytics import models as reporting_analytics_models  # noqa: F401
from app.modules.api_contracts import models as api_contract_models  # noqa: F401
from app.modules.database_platform import models as database_platform_models  # noqa: F401
from app.modules.files_documents import models as files_documents_models  # noqa: F401
from app.modules.security_compliance import models as security_compliance_models  # noqa: F401
from app.modules.integration_hub import models as integration_hub_models  # noqa: F401
from app.api.domain_routers import import_domain_models

# Mockscreen wiring: models of every *_screens domain package.
import_domain_models()

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

settings = get_platform_settings()
# Migrations run as the schema owner (MIGRATION_DATABASE_URL); the API's DATABASE_URL may be the
# non-superuser runtime role, which cannot create tables. Unset MIGRATION_DATABASE_URL = DATABASE_URL.
# "%" is escaped because alembic's config is a ConfigParser (passwords may contain it).
config.set_main_option("sqlalchemy.url", settings.owner_database_url.replace("%", "%%"))

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(
        url=settings.owner_database_url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    configuration = config.get_section(config.config_ini_section, {})
    connectable = async_engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations_online() -> None:
    if sys.platform == "win32":
        # psycopg async cannot use the Windows Proactor loop.
        asyncio.run(
            run_async_migrations(),
            loop_factory=asyncio.SelectorEventLoop,
        )
    else:
        asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
























