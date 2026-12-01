"""Seed the throwaway UAT database for gap1 P2-10 (UAT accounts only; refuses any database but the UAT one).

Run from praclegal/backend with the venv:  .venv\\Scripts\\python.exe ..\\..\\docs\\gap-implementation-1\\P2-10\\uat\\seed_uat.py
Prints the ids as JSON for the Playwright script. The password comes from UAT_PASSWORD (never a real one).
"""

import json
import os
import sys

URL = os.environ.get("DATABASE_URL", "")
if "127.0.0.1:47832/praclegal_uat" not in URL:
    sys.exit("refusing: DATABASE_URL is not the gap1 P2-10 UAT database")

from app.auth import password_hasher  # noqa: E402
from app.db import SessionLocal  # noqa: E402
from app.models import Membership, Organisation, User  # noqa: E402
from sqlalchemy import select  # noqa: E402

PASSWORD = os.environ["UAT_PASSWORD"]
ids: dict[str, str] = {}
with SessionLocal.begin() as db:
    def org(name: str) -> Organisation:
        row = db.scalar(select(Organisation).where(Organisation.name == name))
        if row is None:
            row = Organisation(name=name)
            db.add(row)
            db.flush()
        return row

    firm, other = org("UAT-GAP1-P2-10 Firm"), org("UAT-GAP1-P2-10 Other Firm")
    ids["org"], ids["other"] = firm.id, other.id
    for username, role, home in (("uat_p210_author", "owner", firm), ("uat_p210_reviewer", "editor", firm),
                                 ("uat_p210_viewer", "viewer", firm), ("uat_p210_outsider", "owner", other)):
        user = db.scalar(select(User).where(User.username == username))
        if user is None:
            user = User(username=username, email=f"{username}@example.test", name=username.replace("uat_p210_", "UAT ").title(),
                        password_hash=password_hasher.hash(PASSWORD))
            db.add(user)
            db.flush()
            db.add(Membership(user_id=user.id, organisation_id=home.id, role=role))
        ids[username] = user.id
print(json.dumps(ids))
