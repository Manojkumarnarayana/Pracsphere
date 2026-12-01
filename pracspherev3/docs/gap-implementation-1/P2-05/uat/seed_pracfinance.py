"""gap1 P2-05 Pass A only: fictional PracFinance data so a billing request from the UAT pracworkos job can draft an invoice.

Runs against a THROWAWAY database only (the P2-05 UAT PostgreSQL on 127.0.0.1:49332, database p205_pracfinance_uat with migrations 001-191
applied by scripts.reset_dev_db --migrate). It refuses any other host, port or database.

    cd D:\\pracspherev3-gap1\\p2-05\\pracfinance\\backend
    $env:PRACFINANCE_DATABASE_URL = "postgresql+asyncpg://uat:<throwaway password>@127.0.0.1:49332/p205_pracfinance_uat"
    $env:UAT_PARTY_ID = "<PracHub party id of the UAT client>"
    .venv\\Scripts\\python ..\\..\\docs\\gap-implementation-1\\P2-05\\uat\\seed_pracfinance.py

Creates once: organisation and company ``UAT-GAP1-P2-05 Org`` (``scripts.seed_billing_demo.bootstrap_entity``: periods, chart of accounts,
billing settings with receivable / revenue / GST accounts) and customer ``UAT-GAP1-P2-05 Client Pvt Ltd`` linked to the PracHub party.
Prints the legal entity id for PRACFINANCE_PLATFORM_LEGAL_ENTITY_IDS.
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

ORG_NAME = "UAT-GAP1-P2-05 Org"
CUSTOMER = "UAT-GAP1-P2-05 Client Pvt Ltd"


def _check_target() -> None:
    url = os.environ.get("PRACFINANCE_DATABASE_URL", "")
    parts = urlsplit(url.replace("postgresql+asyncpg://", "postgresql://", 1))
    if parts.hostname not in ("127.0.0.1", "localhost") or parts.port != 49332 or not (parts.path or "").lstrip("/").startswith("p205_pracfinance"):
        sys.exit("refused: PRACFINANCE_DATABASE_URL must name a p205_pracfinance* database on the throwaway UAT PostgreSQL 127.0.0.1:49332")


async def seed() -> dict:
    from sqlalchemy import select

    import app.accounting.models  # noqa: F401  (every table an audit row points at must be known)
    from app.accounting.models import LegalEntity, Organisation
    from app.db.session import SessionLocal, engine
    from app.modules.billing.models import Customer
    from scripts.seed_billing_demo import bootstrap_entity

    party_id = os.environ["UAT_PARTY_ID"].strip()
    try:
        async with SessionLocal() as session:
            org = await session.scalar(select(Organisation).where(Organisation.name == ORG_NAME))
            if org is None:
                await bootstrap_entity(session, org_name=ORG_NAME, subject="uat-p205-finance", display_name="UAT Accountant", entity_code="P205")
        async with SessionLocal() as session:
            org = await session.scalar(select(Organisation).where(Organisation.name == ORG_NAME))
            entity = await session.scalar(select(LegalEntity).where(LegalEntity.organisation_id == org.id))
            customer = await session.scalar(select(Customer).where(Customer.legal_entity_id == entity.id, Customer.name == CUSTOMER))
            if customer is None:
                customer = Customer(organisation_id=org.id, legal_entity_id=entity.id, code="UAT-P205-C1", name=CUSTOMER, billing_address="1 Fictional Road",
                                    city="Hyderabad", state_code="36", pincode="500001", credit_terms_days=30, gst_registration_type="unregistered",
                                    active=True)
                session.add(customer)
            customer.party_id, customer.party_name = party_id, CUSTOMER
            await session.commit()
            return {"organisation_id": org.id, "legal_entity_id": entity.id, "customer_id": customer.id, "party_id": party_id}
    finally:
        await engine.dispose()


if __name__ == "__main__":
    _check_target()
    os.chdir(BACKEND)
    print(json.dumps(asyncio.run(seed()), indent=2))
