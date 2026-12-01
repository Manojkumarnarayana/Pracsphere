"""gap1 P1-02 UAT fixture for PracROC (throwaway database only; fictional data, no real identifiers).

Creates (or refreshes) the firm tenant that the PracAuth firm maps to (slug `uat-firm`; run the API with
PRACAUTH_DEFAULT_ORG=uat-firm) and one company `UAT-GAP1-P1-02 Client Pvt Ltd` linked to the PracHub party in
UAT_PARTY_ID, so PracHub "Start work" finds it (no `no_entity`). Re-running is safe.

Run after `alembic upgrade head` on the same DATABASE_URL, from pracROC/backend with the backend venv:
    $env:DATABASE_URL = "sqlite:///D:/pracspherev3-gap1/p1-02/.scratch/pracroc/uat.db"   # or the 48032 p102_pracroc DB
    $env:UAT_PARTY_ID = "<PracHub party id of the UAT client>"
    python ..\\..\\docs\\gap-implementation-1\\P1-02\\uat\\seed_pracroc.py
It refuses any DATABASE_URL that is not SQLite under .scratch or the throwaway PostgreSQL on 127.0.0.1:48032.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[4] / "pracROC" / "backend"
sys.path.insert(0, str(BACKEND))

TENANT_SLUG = "uat-firm"
ENTITY_CODE = "UAT-P102"
ENTITY_NAME = "UAT-GAP1-P1-02 Client Pvt Ltd"
FAKE_CIN = "U00000XX2026PTC000102"  # obviously fake: state code XX, serial 000102


def _safe(url: str) -> bool:
    url = url.lower()
    if url.startswith("sqlite:"):
        return ".scratch" in url.replace("\\", "/")
    return "@127.0.0.1:48032/p102_pracroc" in url


def main() -> int:
    url = os.environ.get("DATABASE_URL", "")
    party_id = os.environ.get("UAT_PARTY_ID", "").strip()
    if not _safe(url):
        print("Refusing: DATABASE_URL must be SQLite under .scratch or postgresql on 127.0.0.1:48032/p102_pracroc*")
        return 2
    if not party_id:
        print("Set UAT_PARTY_ID to the PracHub party id of the UAT client")
        return 2

    from sqlalchemy import select

    from app.core.database import SessionLocal
    from app.models.entity import Entity
    from app.models.tenant import Tenant

    with SessionLocal() as db:
        tenant = db.scalar(select(Tenant).where(Tenant.slug == TENANT_SLUG))
        if tenant is None:
            tenant = Tenant(name="UAT Firm (gap1 P1-02)", slug=TENANT_SLUG, is_active=True)
            db.add(tenant)
            db.flush()
        entity = db.scalar(select(Entity).where(Entity.tenant_id == tenant.id, Entity.entity_code == ENTITY_CODE))
        if entity is None:
            entity = Entity(tenant_id=tenant.id, entity_code=ENTITY_CODE, legal_name=ENTITY_NAME, entity_type="PRIVATE_LIMITED",
                            cin=FAKE_CIN, status="ACTIVE")
            db.add(entity)
        entity.party_id = party_id
        entity.party_name = ENTITY_NAME
        entity.party_entity_type = "company_private"
        entity.party_identifier = FAKE_CIN
        db.commit()
        print(f"tenant {tenant.slug} {tenant.id}; entity {entity.legal_name} {entity.id} -> party {party_id}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
