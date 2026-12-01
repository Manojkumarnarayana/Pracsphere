#!/usr/bin/env python3
r"""E2E audit 1, J10: pracworkos sign-in wrapper, leaver switch and database role (Pass A `local`).

    python j10_pracworkos.py

1. Sign in through pracworkos (/api/v1/auth/login, delegated to PracAuth) as admin, member-2, no-grant, client, firm-B.
2. Leaver: member-2 signs in (local access + refresh cookie), PracAuth disables member-2, the local refresh must fail
   and the session must end; member-2 is re-enabled at the end.
3. Database role: run the API as the non-superuser runtime role (PRACWORKOS_RUNTIME_DB_PASSWORD +
   PRACWORKOS_DB_CONNECT_AS_RUNTIME=true in the THROWAWAY env), check rolsuper/rolbypassrls of the connected role and that
   signed-in reads still work; then restore the env (owner connection, as live today: IDG-1-018).
Writes evidence/pracworkos.json.
"""
from __future__ import annotations

import json
import re
import secrets
import subprocess
import time

import j10lib as L

API = "http://pracworkos-api:8000"
ENVF = L.J00ENV / "e2e1-pracworkos.env"
ADMIN = {"X-PracAuth-Admin-Key": L.AUTH_ADMIN_KEY}
out = {"pass": "local", "checks": []}


def rec(name, code, ok, note=""):
    out["checks"].append({"check": name, "code": code, "ok": ok, "note": str(note)[:200]})
    print(("PASS " if ok else "FAIL ") + f"{name:58} {code} {str(note)[:120]}")


def login(role):
    tenant, email = L.ROLES[role]
    return L.inner([{"i": 0, "m": "POST", "url": API + "/api/v1/auth/login", "body": {"email": email, "password": L.PASSWORD}}])[0]


def setenv(name, value):
    t = ENVF.read_text(encoding="utf-8-sig")
    if re.search(rf"(?m)^{name}=", t):
        t = re.sub(rf"(?m)^{name}=.*$", f"{name}={value}", t)
    else:
        t = t.rstrip() + f"\n{name}={value}\n"
    ENVF.write_text(t, encoding="utf-8")


def wait():
    for _ in range(60):
        if L.inner([{"i": 0, "m": "GET", "url": API + "/api/v1/system/info"}])[0]["code"] == 200:
            return
        time.sleep(3)


def psql(sql):
    return subprocess.run(["docker", "exec", "e2e1-pracworkos-postgres-1", "sh", "-c",
                           f'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -At -c "{sql}"'], capture_output=True, text=True).stdout.strip()


def main():
    L.dc("e2e1-pracworkos", "up", "-d", "--no-build", "postgres", "redis", "api")
    wait()
    for role in ("admin", "no-grant", "client-owner", "firmb-admin"):
        a = login(role)
        ok = a["code"] in (200, 201) if role == "admin" else a["code"] in (401, 403)
        rec(f"sign in via pracworkos as {role}", a["code"], ok, a["body"][:120] if a["code"] >= 300 else "token issued")
    # leaver switch through the wrapped session
    a = login("member2")
    body = json.loads(a["body"]) if a["code"] == 200 else {}
    access, refresh = body.get("access_token"), body.get("refresh_token")
    rec("member-2 signs in", a["code"], a["code"] == 200, f"refresh_in_body={bool(refresh)}")
    tid = json.loads((L.ROOT / "docs/e2e-audit-1/J00/evidence/pracauth-seed.json").read_text())["tenants"]["e2e1-firm-a"]
    c, b, _ = L.http("GET", f"{L.AUTH}/v1/admin/tenants/{tid}/users?email=member-2@firm-a.e2e1.test", headers=ADMIN)
    uid = b["users"][0]["id"]
    try:
        c, _, _ = L.http("PATCH", f"{L.AUTH}/v1/admin/users/{uid}/status", headers=ADMIN, body={"status": "DISABLED"})
        rec("PracAuth disables member-2", c, c == 204)
        me = L.inner([{"i": 0, "m": "GET", "url": API + "/api/v1/auth/me", "token": access}])[0]
        rec("old local access token right after disable (<=10 min by design)", me["code"], True, "informational")
        if refresh:
            r = L.inner([{"i": 0, "m": "POST", "url": API + "/api/v1/auth/refresh", "body": {"refresh_token": refresh}}])[0]
            rec("local refresh after disable is refused", r["code"], r["code"] in (401, 403), r["body"][:120])
        a = login("member2")
        rec("new sign-in after disable is refused", a["code"], a["code"] in (401, 403), a["body"][:120])
    finally:
        c, _, _ = L.http("PATCH", f"{L.AUTH}/v1/admin/users/{uid}/status", headers=ADMIN, body={"status": "ACTIVE"})
        rec("member-2 re-enabled", c, c == 204)
    # database role
    out["owner_role"] = psql("select rolname||' super='||rolsuper||' bypassrls='||rolbypassrls from pg_roles where rolname=current_user")
    setenv("PRACWORKOS_RUNTIME_DB_PASSWORD", secrets.token_urlsafe(24))
    setenv("PRACWORKOS_DB_CONNECT_AS_RUNTIME", "true")
    try:
        L.dc("e2e1-pracworkos", "up", "-d", "--no-build", "migrate", "api")
        wait()
        time.sleep(5)
        conns = psql("select distinct a.usename||' super='||r.rolsuper||' bypassrls='||r.rolbypassrls from pg_stat_activity a "
                     "join pg_roles r on r.rolname=a.usename where a.datname=current_database() and a.usename is not null")
        out["runtime_connections"] = conns
        rec("API connects as non-superuser runtime role", 0, "pracworkos_runtime super=f bypassrls=f" in conns, conns.replace("\n", "; "))
        a = login("admin")
        tok = json.loads(a["body"]).get("access_token") if a["code"] == 200 else None
        r = L.inner([{"i": 0, "m": "GET", "url": API + "/api/v1/auth/me", "token": tok}])[0]
        rec("signed-in read works under RLS role", r["code"], r["code"] == 200, r["body"][:100])
        logs = L.dc("e2e1-pracworkos", "logs", "--tail", "200", "api").stdout
        rec("no database_role_bypasses_rls warning at start", 0, "database_role_bypasses_rls" not in logs)
    finally:
        setenv("PRACWORKOS_DB_CONNECT_AS_RUNTIME", "false")
        L.dc("e2e1-pracworkos", "up", "-d", "--no-build", "api")
    L.save("pracworkos.json", out)
    L.dc("e2e1-pracworkos", "stop")


if __name__ == "__main__":
    main()
