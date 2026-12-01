from __future__ import annotations

import argparse
import asyncio
import sys
from uuid import uuid4

from sqlalchemy import select

from app.core.config import get_platform_settings
from app.core.resources import PlatformResources
from app.modules.identity_access.constants import (
    PLATFORM_ORGANIZATION_SLUG,
    PLATFORM_OWNER_ROLE_KEY,
    PrincipalType,
    RoleAssignmentSource,
    RoleScope,
    WorkspaceType,
)
from app.modules.identity_access.models import Organization, Role, RoleAssignment
from app.modules.identity_access.schemas import UserCreate, WorkspaceCreate
from app.modules.identity_access.service import IdentityAccessService


async def run(args: argparse.Namespace) -> None:
    settings = get_platform_settings()
    resources = PlatformResources(settings, owner=True)  # MIGRATION_DATABASE_URL: sees every organization

    try:
        async with resources.session_factory() as session:
            service = IdentityAccessService(session)
            await service.seed_defaults()

            existing = await service.repository.get_user_by_email(
                args.email.strip().lower()
            )
            # The lookup above autobegins a transaction; create_user opens its own.
            await session.commit()

            if existing is None:
                user = await service.create_user(
                    UserCreate(
                        email=args.email,
                        display_name=args.display_name,
                    )
                )
                print(f"Created user: {user.id} {user.email}")
            else:
                user = existing
                print(f"Existing user: {user.id} {user.email}")

            if args.platform_owner:
                platform = await session.scalar(
                    select(Organization).where(
                        Organization.kind == "PLATFORM"
                    )
                )
                if platform is None:
                    platform = Organization(
                        slug=PLATFORM_ORGANIZATION_SLUG,
                        name="PracWorkOS Platform",
                        kind="PLATFORM",
                        status="ACTIVE",
                        created_by_user_id=user.id,
                    )
                    session.add(platform)
                    await session.flush()

                role = await session.scalar(
                    select(Role).where(
                        Role.key == PLATFORM_OWNER_ROLE_KEY,
                        Role.is_system.is_(True),
                    )
                )
                if role is None:
                    raise RuntimeError(
                        "platform_owner role was not seeded"
                    )

                existing_assignment = await session.scalar(
                    select(RoleAssignment.id).where(
                        RoleAssignment.principal_type
                        == PrincipalType.USER.value,
                        RoleAssignment.principal_id == user.id,
                        RoleAssignment.role_id == role.id,
                        RoleAssignment.scope_type
                        == RoleScope.PLATFORM.value,
                        RoleAssignment.scope_id.is_(None),
                        RoleAssignment.revoked_at.is_(None),
                    )
                )
                if existing_assignment is None:
                    session.add(
                        RoleAssignment(
                            organization_id=None,
                            principal_type=PrincipalType.USER.value,
                            principal_id=user.id,
                            role_id=role.id,
                            scope_type=RoleScope.PLATFORM.value,
                            scope_id=None,
                            granted_by_user_id=user.id,
                            source=RoleAssignmentSource.BOOTSTRAP.value,
                        )
                    )
                    await session.commit()
                print(f"Platform owner: {user.id}")

            if args.workspace_name:
                workspace = await service.create_workspace(
                    user.id,
                    WorkspaceCreate(
                        name=args.workspace_name,
                        workspace_type=WorkspaceType(args.workspace_type),
                    ),
                )
                print(f"Created workspace: {workspace.id} {workspace.name}")

            print()
            print("Bootstrap identity user ID:")
            print(user.id)
    finally:
        await resources.close()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Bootstrap the first PracWorkOS identity/workspace.",
    )
    parser.add_argument("--email", required=True)
    parser.add_argument("--display-name", required=True)
    parser.add_argument("--workspace-name")
    parser.add_argument(
        "--platform-owner",
        action="store_true",
        help="Create the singleton PLATFORM organization and grant platform_owner.",
    )
    parser.add_argument(
        "--workspace-type",
        default=WorkspaceType.PERSONAL.value,
        choices=[item.value for item in WorkspaceType],
    )

    args = parser.parse_args()
    if sys.platform == "win32":  # async psycopg cannot run on the Proactor loop
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(run(args))


if __name__ == "__main__":
    main()
