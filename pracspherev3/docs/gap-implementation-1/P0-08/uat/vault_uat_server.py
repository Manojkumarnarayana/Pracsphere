"""PracVault Pass A server (gap1 P0-08): PracVault API + built web app on 127.0.0.1:<port>, in AUTH_MODE=pracauth against
an in-process fake PracAuth whose hosted sign-in page runs on 127.0.0.1:<port+1>. Throwaway SQLite in <workdir>.

    cd D:\\pracspherev3-gap1\\p0-08\\PracVault\\backend
    .venv\\Scripts\\python ..\\..\\docs\\gap-implementation-1\\P0-08\\uat\\vault_uat_server.py <workdir> <web dist> 28130

UAT accounts (synthetic): uat-admin@db2.in (app:pracvault:admin), uat-staff@db2.in (app:pracvault:member),
uat-nogrant@db2.in (no PracVault grant).
"""
import os
import sys
from pathlib import Path

workdir, dist, port = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), int(sys.argv[3])
workdir.mkdir(parents=True, exist_ok=True)
from cryptography.fernet import Fernet  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, os.getcwd())  # PracVault/backend
from app.vendor.pracauth_client.testing import FakePracAuth  # noqa: E402

fake = FakePracAuth(issuer="http://pracauth.test", tenant="pracsphere")
os.environ.update({
    "DATABASE_URL": f"sqlite:///{(workdir / 'pracvault-uat.db').as_posix()}", "STORAGE_DIR": str(workdir / "storage"),
    "SECRET_KEY": "uat-only-" + os.urandom(16).hex(), "ADMIN_USERNAME": "uat-admin@db2.in", "ADMIN_PASSWORD": os.urandom(12).hex(),
    "AUTH_MODE": "pracauth", "PRACAUTH_URL": "http://pracauth.test", "PRACAUTH_ISSUER": "http://pracauth.test",
    "PRACAUTH_TENANT": "pracsphere", "PRACAUTH_TENANT_ID": fake.tenant_id, "PRACAUTH_APP_KEY": "pracvault",
    "PRACAUTH_EMAIL_DOMAIN": "db2.in", "PRACAUTH_ADMIN_KEY": fake.admin_key,
    "PRACAUTH_RETURN_TO": f"http://127.0.0.1:{port}/login", "PRACAUTH_RECHECK_SECONDS": "5",  # short cache so UAT runs fast
    "CREDENTIALS_KEY": Fernet.generate_key().decode(), "CORS_ORIGINS": f"http://127.0.0.1:{port}",
})
for email, roles in (("uat-admin@db2.in", ["app:pracvault:admin"]), ("uat-staff@db2.in", ["app:pracvault:member"]),
                     ("uat-nogrant@db2.in", ["app:practax:member"])):
    fake.add_user(email, "unused-" + os.urandom(8).hex(), roles=roles, display_name=email.split("@")[0])

from app import pracauth  # noqa: E402
from app.main import app  # noqa: E402
from app.vendor.pracauth_client import PracAuthClient  # noqa: E402
from harness import SPA, hosted_signin_app, serve, wait_forever  # noqa: E402

pracauth.set_client(PracAuthClient("http://pracauth.test", issuer="http://pracauth.test", tenant="pracsphere",
                                   admin_key=fake.admin_key, transport=fake.transport()))
app.mount("/", SPA(directory=str(dist), html=True), name="spa")
servers = [serve(app, port), serve(hosted_signin_app(fake), port + 1)]
print(f"PracVault UAT on http://127.0.0.1:{port} (sign-in http://127.0.0.1:{port + 1})", flush=True)
wait_forever(servers)
