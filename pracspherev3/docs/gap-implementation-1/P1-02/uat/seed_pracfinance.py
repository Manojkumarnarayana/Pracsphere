"""gap1 P1-02 Pass A only: fictional PracFinance data for the lead -> engagement -> job -> invoice UAT. Nothing here comes from a real client.

Runs against a THROWAWAY database only (the P1-02 UAT PostgreSQL on 127.0.0.1:48032, database p102_pracfinance_uat with migrations 001-189
applied by scripts.reset_dev_db --migrate). It refuses any other host or port.

    cd D:\\pracspherev3-gap1\\p1-02\\pracfinance\\backend
    $env:PRACFINANCE_DATABASE_URL = "postgresql+asyncpg://uat:<throwaway password>@127.0.0.1:48032/p102_pracfinance_uat"
    $env:UAT_PARTY_ID = "<PracHub party id of the UAT client>"
    $env:UAT_PREPARER_PRACAUTH_ID = "<fake PracAuth user id (sub) of UAT Accountant>"; $env:UAT_PREPARER_EMAIL = "<its e-mail>"
    $env:UAT_APPROVER_PRACAUTH_ID = "<fake PracAuth user id (sub) of UAT Approver>";   $env:UAT_APPROVER_EMAIL = "<its e-mail>"
    .venv\\Scripts\\python ..\\..\\docs\\gap-implementation-1\\P1-02\\uat\\seed_pracfinance.py

Creates once (a second run only fills what is missing and prints the same ids):
* organisation and company ``UAT-GAP1-P1-02 Org`` (``scripts.seed_billing_demo.bootstrap_entity``: years, periods, chart of accounts, billing
  settings with receivable/revenue/GST accounts, so a drafted invoice has its default accounts);
* customer ``UAT-GAP1-P1-02 Client Pvt Ltd`` (Telangana, unregistered) linked to PracHub party ``UAT_PARTY_ID``;
* ``uat-p102-preparer`` (UAT Accountant: billing view/manage/post, no approve) and ``uat-p102-approver`` (UAT Approver: also billing.approve), each
  linked to its PracAuth user id (``security_users.pracauth_user_id``) and e-mail, so the hosted sign-in finds them. In PracAuth give the preparer
  ``app:pracfinance:member`` and the approver ``app:pracfinance:manager`` (the level roles are applied at sign-in; manager carries billing.approve).

Prints JSON with the organisation, company, customer and user ids: put ``legal_entity_id`` into PRACFINANCE_PLATFORM_LEGAL_ENTITY_IDS and
``organisation_id`` into PRACFINANCE_PRACAUTH_DEFAULT_ORG.
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path
from urllib.parse import urlsplit

BACKEND = Path(__file__).resolve().parents[4] / "pracfinance" / "backend"
sys.path.insert(0, str(BACKEND))

ORG_NAME = "UAT-GAP1-P1-02 Org"
CUSTOMER = "UAT-GAP1-P1-02 Client Pvt Ltd"
PREPARER, APPROVER = "uat-p102-preparer", "uat-p102-approver"
PREPARER_CODES = ["billing.view", "billing.manage", "billing.post", "setup.view", "accounting.view", "finance_home.view"]
APPROVER_CODES = PREPARER_CODES + ["billing.approve"]


def _check_target() -> None:
    url = os.environ.get("PRACFINANCE_DATABASE_URL", "")
    parts = urlsplit(url.replace("postgresql+asyncpg://", "postgresql://", 1))
    if parts.hostname not in ("127.0.0.1", "localhost") or parts.port != 48032 or not (parts.path or "").lstrip("/").startswith("p102_pracfinance"):
        sys.exit("refused: PRACFINANCE_DATABASE_URL must name a p102_pracfinance* database on the throwaway UAT PostgreSQL 127.0.0.1:48032")


def _need(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        sys.exit(f"{name} is required")
    return value


async def _role(session, organisation_id: str, code: str, name: str, codes: list[str]):
    from sqlalchemy import select

    from app.modules.security.models import RolePermission, SecurityPermission, SecurityRole

    role = await session.scalar(select(SecurityRole).where(SecurityRole.organisation_id == organisation_id, SecurityRole.code == code))
    if role is None:
        role = SecurityRole(organisation_id=organisation_id, code=code, name=name, active=True)
        session.add(role)
        await session.flush()
        for c in codes:
            perm = await session.scalar(select(SecurityPermission).where(SecurityPermission.code == c))
            if perm is not None:  # a code the catalogue does not know is skipped, never invented
                session.add(RolePermission(role_id=role.id, permission_id=perm.id))
    return role


async def _user(session, organisation_id: str, subject: str, display: str, pracauth_id: str, email: str | None, role) -> str:
    from sqlalchemy import select, update

    from app.modules.security.models import SecurityUser, UserRoleAssignment

    user = await session.scalar(select(SecurityUser).where(SecurityUser.organisation_id == organisation_id, SecurityUser.external_subject == subject))
    if user is None:
        user = SecurityUser(organisation_id=organisation_id, external_subject=subject, display_name=display, email=email, active=True)
        session.add(user)
        await session.flush()
    else:
        user.display_name, user.email = display, email or user.email
    await session.execute(update(SecurityUser).where(SecurityUser.id == user.id).values(pracauth_user_id=pracauth_id))
    have = await session.scalar(select(UserRoleAssignment).where(UserRoleAssignment.user_id == user.id, UserRoleAssignment.role_id == role.id))
    if have is None:
        session.add(UserRoleAssignment(user_id=user.id, role_id=role.id, legal_entity_id=None, active=True))
    return user.id


async def seed() -> dict:
    from sqlalchemy import select

    import app.accounting.models  # noqa: F401  (every table an audit row points at must be known)
    from app.accounting.models import LegalEntity, Organisation
    from app.db.session import SessionLocal, engine
    from app.modules.billing.models import Customer
    from scripts.seed_billing_demo import bootstrap_entity

    party_id = _need("UAT_PARTY_ID")
    prep_id, appr_id = _need("UAT_PREPARER_PRACAUTH_ID"), _need("UAT_APPROVER_PRACAUTH_ID")
    prep_mail, appr_mail = os.environ.get("UAT_PREPARER_EMAIL") or None, os.environ.get("UAT_APPROVER_EMAIL") or None
    try:
        async with SessionLocal() as session:
            org = await session.scalar(select(Organisation).where(Organisation.name == ORG_NAME))
            if org is None:
                await bootstrap_entity(session, org_name=ORG_NAME, subject=PREPARER, display_name="UAT Accountant", entity_code="P102")
        async with SessionLocal() as session:
            org = await session.scalar(select(Organisation).where(Organisation.name == ORG_NAME))
            entity = await session.scalar(select(LegalEntity).where(LegalEntity.organisation_id == org.id))
            prep_role = await _role(session, org.id, "uat-p102-preparer", "UAT P1-02 preparer (no approval)", PREPARER_CODES)
            appr_role = await _role(session, org.id, "uat-p102-approver", "UAT P1-02 approver", APPROVER_CODES)
            ids = {"preparer_user_id": await _user(session, org.id, PREPARER, "UAT Accountant", prep_id, prep_mail, prep_role),
                   "approver_user_id": await _user(session, org.id, APPROVER, "UAT Approver", appr_id, appr_mail, appr_role)}
            customer = await session.scalar(select(Customer).where(Customer.legal_entity_id == entity.id, Customer.name == CUSTOMER))
            if customer is None:
                customer = Customer(organisation_id=org.id, legal_entity_id=entity.id, code="UAT-P102-C1", name=CUSTOMER, billing_address="1 Fictional Road",
                                    city="Hyderabad", state_code="36", pincode="500001", credit_terms_days=30, gst_registration_type="unregistered",
                                    active=True)
                session.add(customer)
            customer.party_id, customer.party_name = party_id, CUSTOMER
            await session.commit()
            return {"organisation_id": org.id, "legal_entity_id": entity.id, "customer_id": customer.id, "party_id": party_id, **ids,
                    "env": {"PRACFINANCE_PLATFORM_LEGAL_ENTITY_IDS": entity.id, "PRACFINANCE_PRACAUTH_DEFAULT_ORG": org.id}}
    finally:
        await engine.dispose()


if __name__ == "__main__":
    _check_target()
    os.chdir(BACKEND)  # settings read backend-relative paths; the worktree backend has no .env
    print(json.dumps(asyncio.run(seed()), indent=2))
