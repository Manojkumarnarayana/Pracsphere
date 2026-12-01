"""Seed the throwaway Pass A database for gap1 P2-03 with UAT fixtures only (never production data).

Run from pracROC/backend with the UAT environment (DATABASE_URL pointing at the gap1p203 compose Postgres):
    .venv/Scripts/python ../../docs/gap-implementation-1/P2-03/uat/seed_uat.py
Creates one firm, three users (preparer = admin, reviewer = member, viewer = member without grants) and the company
"UAT-GAP1-P2-03 Pvt Ltd" with a share capital register (authorised and paid-up Rs. 1,00,000; 10,000 shares of Rs. 10),
two members and two directors. The password comes from UAT_PASSWORD (default for the throwaway stack only).
"""

import os
import sys
from datetime import date
from decimal import Decimal

sys.path.insert(0, os.getcwd())

from sqlalchemy import create_engine, select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.models import *  # noqa: E402,F401,F403  (registers every model)
from app.models.director_kmp_appointment import DirectorKmpAppointment  # noqa: E402
from app.models.director_kmp_compliance_status import DirectorKmpComplianceStatus  # noqa: E402
from app.models.director_kmp_person import DirectorKmpPerson  # noqa: E402
from app.models.entity import Entity  # noqa: E402
from app.models.entity_address import EntityAddress  # noqa: E402
from app.models.share_capital_profile import ShareCapitalProfile  # noqa: E402
from app.models.share_class import ShareClass  # noqa: E402
from app.models.shareholder_holding import ShareholderHolding  # noqa: E402
from app.models.shareholder_membership import ShareholderMembership  # noqa: E402
from app.models.shareholder_person import ShareholderPerson  # noqa: E402
from app.models.tenant import Tenant  # noqa: E402
from app.models.tenant_membership import TenantMembership  # noqa: E402
from app.models.user import User  # noqa: E402

PASSWORD = os.environ.get("UAT_PASSWORD", "Uat-P203-throwaway-only")
COMPANY = "UAT-GAP1-P2-03 Pvt Ltd"

if "47601" not in settings.database_url:
    raise SystemExit("Refusing to seed: DATABASE_URL is not the gap1p203 throwaway database")

engine = create_engine(settings.database_url)
with Session(engine) as db:
    if db.execute(select(Entity).where(Entity.legal_name == COMPANY)).scalar_one_or_none():
        print("already seeded")
        raise SystemExit(0)
    tenant = Tenant(name="UAT Firm P2-03", slug="uat-firm-p203")
    db.add(tenant)
    db.flush()
    for key, role in (("preparer", "admin"), ("reviewer", "member"), ("viewer", "member")):
        user = User(email=f"uat.{key}@example.test", full_name=f"UAT {key.title()}", password_hash=hash_password(PASSWORD), is_active=True)
        db.add(user)
        db.flush()
        db.add(TenantMembership(tenant_id=tenant.id, user_id=user.id, role=role, is_active=True))
    entity = Entity(tenant_id=tenant.id, entity_code="ENT-00001", legal_name=COMPANY, entity_type="PRIVATE_LIMITED",
                    status="ACTIVE", authorised_capital="100000", paid_up_capital="100000", incorporation_date=date(2024, 4, 1))
    db.add(entity)
    db.flush()
    db.add(EntityAddress(tenant_id=tenant.id, entity_id=entity.id, address_type="REGISTERED", line1="UAT Plot 7", city="Hyderabad",
                         state="Telangana", postal_code="500001", country="India", is_primary=True))
    profile = ShareCapitalProfile(tenant_id=tenant.id, entity_id=entity.id, authorised_capital=Decimal(100000), issued_capital=Decimal(100000),
                                  subscribed_capital=Decimal(100000), paid_up_capital=Decimal(100000))
    db.add(profile)
    db.flush()
    db.add(ShareClass(tenant_id=tenant.id, capital_profile_id=profile.id, class_code="EQ", class_name="Equity shares", security_type="EQUITY",
                      face_value=Decimal(10), authorised_shares=Decimal(10000), issued_shares=Decimal(10000), subscribed_shares=Decimal(10000),
                      paid_up_shares=Decimal(10000)))
    for name, shares, folio in (("UAT MEMBER ONE", "6000", "F-001"), ("UAT MEMBER TWO", "4000", "F-002")):
        person = ShareholderPerson(tenant_id=tenant.id, name=name)
        db.add(person)
        db.flush()
        membership = ShareholderMembership(tenant_id=tenant.id, shareholder_id=person.id, entity_id=entity.id, folio_number=folio,
                                           membership_status="ACTIVE", member_since=date(2024, 4, 1))
        db.add(membership)
        db.flush()
        db.add(ShareholderHolding(tenant_id=tenant.id, shareholder_id=person.id, membership_id=membership.id, share_class="EQUITY",
                                  shares_held=shares, face_value=10, status="ACTIVE"))
    for name, din in (("UAT DIRECTOR ONE", "90000001"), ("UAT DIRECTOR TWO", "90000002")):
        person = DirectorKmpPerson(tenant_id=tenant.id, name=name, din=din)
        db.add(person)
        db.flush()
        db.add(DirectorKmpComplianceStatus(tenant_id=tenant.id, person_id=person.id, din_status="ACTIVE", dir3_kyc_status="ACTIVE"))
        db.add(DirectorKmpAppointment(tenant_id=tenant.id, person_id=person.id, entity_id=entity.id, designation="Director",
                                      appointment_date=date(2024, 4, 1), appointment_status="ACTIVE"))
    db.commit()
    print("seeded", tenant.id, entity.id)
