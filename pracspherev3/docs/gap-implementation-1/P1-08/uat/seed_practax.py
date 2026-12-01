"""gap1 P1-08 UAT fixtures for PracTax (throwaway database only). Run from PracTax/backend with the UAT env set:

    python <worktree>/docs/gap-implementation-1/P1-08/uat/seed_practax.py

Creates (idempotent) client "UAT-GAP1-P1-08 Tax Assessee" (obviously fake PAN) with an ITR for AY 2026-27 and a notice
u/s 143(1). The notes hold a marker that must never appear in a search answer. The UAT low-grant user has no PracTax
grant, so PracHub must not ask PracTax for them (and PracTax answers 403 if asked). Refuses to run unless DATABASE_URL
contains "gap1p108".
"""
from __future__ import annotations

import os
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))

url = os.environ.get("DATABASE_URL", "")
if "gap1p108" not in url:
    sys.exit("refusing: DATABASE_URL must be the throwaway gap1p108 database")

from app.database import SessionLocal, engine  # noqa: E402
from app.migrations import upgrade_schema  # noqa: E402
from app.models import Client, ITRFiling, Notice  # noqa: E402

NAME = "UAT-GAP1-P1-08 Tax Assessee"

upgrade_schema(engine)
with SessionLocal() as db:
    c = db.query(Client).filter(Client.name == NAME).first()
    if c is None:
        c = Client(name=NAME, pan="AAAPU8112K", entity_type="individual", notes="UAT-NOTE-NEVER-IN-SEARCH")
        db.add(c)
        db.flush()
        db.add(ITRFiling(client_id=c.id, ay="2026-27", due_date=date(2026, 7, 31), notes="UAT-NOTE-NEVER-IN-SEARCH"))
        db.add(Notice(client_id=c.id, ay="2026-27", section="143(1)", received_date=date(2026, 10, 1),
                      description="UAT-NOTE-NEVER-IN-SEARCH", notes="UAT-NOTE-NEVER-IN-SEARCH"))
        db.commit()
    print(f"PracTax UAT fixtures ready: client={c.id}")
