"""Install PracFinance with PracAutoMate on an empty PostgreSQL database (PAM-039, PAM-DEP-04).

    python -m scripts.pam_install migrate   [--database-url URL] [--pam-only]
    python -m scripts.pam_install bootstrap [--database-url URL] --org "Acme Traders" --entity ACME --subject first.admin [--display-name "First Admin"]

``migrate`` applies every numbered file of ``backend/migrations`` in order. The repository has no migration tracking table (decision D3) and 88 of the legacy files
cannot be run twice, so:

* On an **empty** database it applies every file. It refuses a database that already has an ``organisations`` table: that database has been installed, and applying the legacy
  files again would fail half way.
* ``--pam-only`` is the upgrade path for a database that is already installed: it applies only the PracAutoMate files (``*_pam_*.sql``), which are all written to be re-run.
  Run it after every update that adds a PracAutoMate migration.

``bootstrap`` creates the first organisation, its first company (legal entity, INR), the current and previous financial years with monthly periods, a small starter chart of
accounts, and the first administrator with every PracAutoMate permission plus the shared permissions PracAutoMate relies on. Everything after that (more companies, users, roles,
the real chart of accounts) is done in the application. The identity is a subject string, because PracFinance has no sign-in of its own yet (GAP-SEC-01): put whatever the
platform's authentication layer will send as ``X-User-Subject``.

``--database-url`` accepts the ``postgresql+asyncpg://`` form the application uses. Without it the application's own setting is used (``PRACFINANCE_DATABASE_URL`` or ``backend/.env``).
"""
from __future__ import annotations

import argparse
import asyncio
import os
import sys
from datetime import date, timedelta
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
MIGRATIONS = BACKEND / "migrations"

STARTER_CHART = (
    ("1000", "Bank", "ASSET"), ("1100", "Trade Receivables", "ASSET"), ("1200", "Input GST", "ASSET"),
    ("2000", "Trade Payables", "LIABILITY"), ("2100", "Output GST", "LIABILITY"),
    ("4000", "Sales", "INCOME"), ("5000", "Purchases", "EXPENSE"), ("5100", "Office Expenses", "EXPENSE"),
)
SHARED_GRANTS = (
    "pulse.view", "setup.view", "setup.manage", "accounting.view", "accounting.post", "accounting.reverse", "bank.view", "bank.manage", "tax.view", "tax.approve",
    "connect.view", "connect.manage", "close.view", "audit.view",
    "company.view", "company.manage", "company.pii.view", "company.kyc.download",
)


def migration_files(pam_only: bool, only: str | None = None) -> list[Path]:
    files = sorted(MIGRATIONS.glob("*.sql"))
    if only:  # an idempotent file that is not a PracAutoMate one (Company Master): select it by a part of its name
        return [path for path in files if only in path.name]
    return [path for path in files if "_pam_" in path.name] if pam_only else files


def asyncpg_dsn(url: str) -> str:
    from sqlalchemy.engine import make_url

    return make_url(url).set(drivername="postgresql").render_as_string(hide_password=False)


async def migrate(url: str, *, pam_only: bool, only: str | None = None) -> list[str]:
    import asyncpg

    if only:
        pam_only = True  # --only is an upgrade of an installed database as well

    connection = await asyncpg.connect(asyncpg_dsn(url))
    applied: list[str] = []
    try:
        installed = await connection.fetchval("select to_regclass('public.organisations') is not null")
        if installed and not pam_only:
            raise SystemExit("This database already has PracFinance tables. Use --pam-only to apply the PracAutoMate migrations of an update; the earlier files cannot be applied twice.")
        if pam_only and not installed:
            raise SystemExit("This database is empty; run 'migrate' without --pam-only to install everything.")
        for path in migration_files(pam_only, only):
            try:
                await connection.execute(path.read_text(encoding="utf-8"))
            except Exception as exc:  # noqa: BLE001 - name the file; a bare database error does not
                raise SystemExit(f"migration {path.name} failed: {exc}") from exc
            applied.append(path.name)
    finally:
        await connection.close()
    return applied


async def bootstrap(*, org_name: str, entity_code: str, subject: str, display_name: str) -> dict:
    from sqlalchemy import select

    from app.accounting.models import Account, AccountType, FinancialYear, LegalEntity, Organisation, Period, PeriodStatus
    from app.db.session import SessionLocal, engine
    from app.modules.automate.permissions import AUTOMATE_PERMISSIONS, SHARED_PERMISSIONS
    from app.modules.security.models import RolePermission, SecurityPermission, SecurityRole, SecurityUser, UserRoleAssignment

    async with SessionLocal() as session:
        if await session.scalar(select(Organisation.id).where(Organisation.name == org_name)):
            raise SystemExit(f"An organisation called {org_name!r} already exists; bootstrap creates the first one only.")
        organisation = Organisation(name=org_name)
        session.add(organisation)
        await session.flush()
        entity = LegalEntity(organisation_id=organisation.id, code=entity_code, name=org_name, functional_currency="INR")
        session.add(entity)
        await session.flush()
        today = date.today()
        this_year = today.year if today.month >= 4 else today.year - 1
        for start_year in (this_year - 1, this_year):
            start, end = date(start_year, 4, 1), date(start_year + 1, 3, 31)
            year = FinancialYear(legal_entity_id=entity.id, name=f"FY {start_year}-{(start_year + 1) % 100:02d}", start_date=start, end_date=end)
            session.add(year)
            await session.flush()
            month = start
            while month <= end:
                following = date(month.year + (month.month == 12), month.month % 12 + 1, 1)
                session.add(Period(legal_entity_id=entity.id, financial_year_id=year.id, name=month.strftime("%b %Y"), start_date=month, end_date=following - timedelta(days=1), status=PeriodStatus.OPEN))
                month = following
        for code, name, kind in STARTER_CHART:
            session.add(Account(legal_entity_id=entity.id, code=code, name=name, account_type=AccountType[kind], active=True, analysis_tags_json=[]))
        user = SecurityUser(organisation_id=organisation.id, external_subject=subject, display_name=display_name, active=True)
        role = SecurityRole(organisation_id=organisation.id, code="pam-administrator", name="PracAutoMate administrator", active=True)
        session.add_all([user, role])
        await session.flush()
        granted = []
        for code in (*AUTOMATE_PERMISSIONS, *SHARED_PERMISSIONS, *SHARED_GRANTS):
            permission = await session.scalar(select(SecurityPermission).where(SecurityPermission.code == code))
            if permission is None:  # the catalogue is seeded by the migrations; a code that is not there is not granted
                continue
            if code in granted:
                continue
            granted.append(code)
            session.add(RolePermission(role_id=role.id, permission_id=permission.id))
        session.add(UserRoleAssignment(user_id=user.id, role_id=role.id, legal_entity_id=None, active=True))
        await session.commit()
        result = {"organisation_id": organisation.id, "legal_entity_id": entity.id, "subject": subject, "permissions_granted": len(granted)}
    await engine.dispose()
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("migrate", "bootstrap"):
        sub.add_parser(name).add_argument("--database-url", help="postgresql+asyncpg://user:password@host:port/database")
    sub.choices["migrate"].add_argument("--pam-only", action="store_true")
    sub.choices["migrate"].add_argument("--only", help="apply only the migration files whose name contains this text (they must be idempotent), for example company_master")
    boot = sub.choices["bootstrap"]
    boot.add_argument("--org", required=True)
    boot.add_argument("--entity", required=True, help="a short code for the first company, for example ACME")
    boot.add_argument("--subject", required=True)
    boot.add_argument("--display-name", default="Administrator")
    args = parser.parse_args(argv)
    if args.database_url:
        os.environ["PRACFINANCE_DATABASE_URL"] = args.database_url  # before the application's engine is created
    if args.command == "migrate":
        from app.core.config import get_settings

        applied = asyncio.run(migrate(args.database_url or get_settings().database_url, pam_only=args.pam_only, only=args.only))
        print(f"applied {len(applied)} migration file(s); the last is {applied[-1] if applied else 'none'}")
        return 0
    result = asyncio.run(bootstrap(org_name=args.org, entity_code=args.entity, subject=args.subject, display_name=args.display_name))
    print(f"created organisation {result['organisation_id']}, company {result['legal_entity_id']}, administrator '{result['subject']}' with {result['permissions_granted']} permissions")
    return 0


if __name__ == "__main__":
    sys.exit(main())
