"""Build a throwaway PracVault SQLite database with UAT fixtures only (gap1 P0-08), for the SQLite -> PostgreSQL rehearsal.

    cd D:\\pracspherev3-gap1\\p0-08\\PracVault\\backend
    .venv\\Scripts\\python ..\\..\\docs\\gap-implementation-1\\P0-08\\uat\\make_vault_fixture.py <empty folder>

Writes <folder>/pracvault.db and <folder>/storage. Local sign-in, synthetic names (UAT-GAP1-P0-08-...), no real data.
"""
import os
import sys
from pathlib import Path

import secrets

ADMIN_PW, STAFF_PW = secrets.token_urlsafe(16), secrets.token_urlsafe(16)  # throwaway, never stored
out = Path(sys.argv[1]).resolve()
out.mkdir(parents=True, exist_ok=True)
if (out / "pracvault.db").exists():
    sys.exit(f"{out / 'pracvault.db'} exists; use an empty folder")
os.environ.update({"DATABASE_URL": f"sqlite:///{(out / 'pracvault.db').as_posix()}", "STORAGE_DIR": str(out / "storage"),
                   "SECRET_KEY": "uat-only-secret-uat-only-secret-0123456789", "ADMIN_USERNAME": "uatadmin",
                   "ADMIN_PASSWORD": ADMIN_PW, "AUTH_MODE": "local",
                   "CREDENTIALS_KEY": "", "PORTAL_ENABLED": "false"})
sys.path.insert(0, os.getcwd())

from cryptography.fernet import Fernet  # noqa: E402

os.environ["CREDENTIALS_KEY"] = Fernet.generate_key().decode()
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

PDF = b"%PDF-1.4\n%UAT-GAP1-P0-08\n"
with TestClient(app) as c:
    tok = c.post("/api/auth/login", json={"username": "uatadmin", "password": ADMIN_PW}).json()["access_token"]
    h = {"Authorization": f"Bearer {tok}"}
    c.post("/api/users", headers=h, json={"username": "uatstaff", "password": STAFF_PW, "role": "staff"})
    for i in range(1, 4):
        cid = c.post("/api/clients", headers=h, json={"name": f"UAT-GAP1-P0-08 Client {i}"}).json()["id"]
        top = c.post(f"/api/clients/{cid}/folders", headers=h, json={"name": "UAT-GAP1-P0-08 Returns"}).json()["id"]
        sub = c.post(f"/api/clients/{cid}/folders", headers=h, json={"name": "FY 2025-26", "parent_id": top}).json()["id"]
        for j in range(2):
            r = c.post("/api/documents", headers=h, data={"client_id": str(cid), "folder_id": str(sub), "title": f"UAT doc {i}.{j}"},
                       files={"file": (f"UAT-GAP1-P0-08-{i}-{j}.pdf", PDF + f"{i}-{j}".encode(), "application/pdf")})
            assert r.status_code == 201, r.text
        c.post("/api/portal-credentials", headers=h, json={"client_id": cid, "portal_type": "gst", "username": f"UATUSER{i:02d}",
                                                          "password": "uat-not-a-real-password"})
    c.post("/api/me/agent-tokens", headers=h, json={"name": "UAT-GAP1-P0-08 token", "days": 1})
    v = c.get("/api/audit/verify", headers=h).json()
print(f"fixture written to {out}; audit chain: {'intact' if v['ok'] else 'BROKEN'} ({v['checked']} rows)")
