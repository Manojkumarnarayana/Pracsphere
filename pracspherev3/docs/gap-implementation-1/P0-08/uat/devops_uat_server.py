"""PracDevOps Pass A server (gap1 P0-08): API + built web app on 127.0.0.1:<port>, fake PracAuth hosted sign-in on <port+1>.

REPO_ROOT points at a scratch folder that holds ONLY the UAT compose copies (projects gap1p008-pracvault and
gap1p008-pracsync), so every docker command PracDevOps runs can only reach the UAT stacks, never a live one.

    cd D:\\pracspherev3-gap1\\p0-08\\PracDevOps\\backend
    .venv\\Scripts\\python ..\\..\\docs\\gap-implementation-1\\P0-08\\uat\\devops_uat_server.py <workdir> <uat repo root> <web dist> 28940
"""
import os
import sys
from pathlib import Path

workdir, repo, dist, port = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), Path(sys.argv[3]).resolve(), int(sys.argv[4])
workdir.mkdir(parents=True, exist_ok=True)
for name in os.listdir(repo):  # refuse anything but the UAT copies
    text = (repo / name / "docker-compose.yml").read_text(encoding="utf-8")
    assert "name: gap1p008-" in text, f"{name} is not a gap1p008 UAT compose file"
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, os.getcwd())  # PracDevOps/backend
from app.vendor.pracauth_client.testing import FakePracAuth  # noqa: E402

fake = FakePracAuth(issuer="http://pracauth.test", tenant="pracsphere")
os.environ.update({
    "DATABASE_URL": f"sqlite:///{(workdir / 'devops-uat.db').as_posix()}", "REPO_ROOT": str(repo),
    "BACKUP_ROOT": str(workdir / "backups"), "SCHEDULER_ENABLED": "false", "HEALTH_TIMEOUT_S": "120",
    "PRACAUTH_URL": "http://pracauth.test", "PRACAUTH_ISSUER": "http://pracauth.test", "PRACAUTH_TENANT": "pracsphere",
    "PRACAUTH_TENANT_ID": fake.tenant_id, "SIGN_IN_ORIGIN": f"http://127.0.0.1:{port + 1}", "HUB_SERVICE_KEY": "",
    "WEB_URL": f"http://127.0.0.1:{port}", "API_URL": f"http://127.0.0.1:{port}",
})
for email, roles in (("uat-admin@db2.in", ["app:pracdevops:admin"]), ("uat-viewer@db2.in", ["app:pracdevops:viewer"]),
                     ("uat-nogrant@db2.in", ["app:pracvault:member"])):
    fake.add_user(email, "unused-" + os.urandom(8).hex(), roles=roles, display_name=email.split("@")[0])

from app import auth  # noqa: E402
from app.main import app  # noqa: E402
from app.vendor.pracauth_client import PracAuthClient  # noqa: E402
from harness import SPA, hosted_signin_app, serve, wait_forever  # noqa: E402

auth.set_client(PracAuthClient("http://pracauth.test", issuer="http://pracauth.test", tenant="pracsphere", transport=fake.transport()))
app.mount("/", SPA(directory=str(dist), html=True), name="spa")
servers = [serve(app, port), serve(hosted_signin_app(fake), port + 1)]
print(f"PracDevOps UAT on http://127.0.0.1:{port} (sign-in http://127.0.0.1:{port + 1}); repo root {repo}", flush=True)
wait_forever(servers)
