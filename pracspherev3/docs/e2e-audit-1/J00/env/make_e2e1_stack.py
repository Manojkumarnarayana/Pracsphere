#!/usr/bin/env python3
r"""E2E audit 1 (J00): make a THROWAWAY compose file and env file for one app from its own docker-compose.yml.

    cd D:\\pracspherev3; python docs\\e2e-audit-1\\J00\\env\\make_e2e1_stack.py <App> [<App> ...]   (or --all)

Writes, next to this script:
  e2e1-<key>.compose.yml  the app's compose, made safe for a throwaway run (see RULES below); committed.
  e2e1-<key>.env          generated secrets and URLs for the throwaway run; git-ignored (*.env).
  e2e1-<key>.review.txt   values the generator could not map safely; read before starting (committed, no secrets).

Start / stop (one journey's stacks at a time, host capacity rule):
  cd D:\\pracspherev3\\docs\\e2e-audit-1\\J00\\env
  docker compose -p e2e1-<key> -f e2e1-<key>.compose.yml --env-file e2e1-<key>.env up -d --build
  docker compose -p e2e1-<key> -f e2e1-<key>.compose.yml --env-file e2e1-<key>.env stop

RULES (why each one exists):
  1. Network: every stock compose joins the LIVE external network `pracsphere` with alias `<key>-api`. A throwaway
     container there would answer live callers. It is replaced by `e2e1-pracsphere` (same aliases).
  2. Images: stock files tag builds `pracroc/backend:latest` etc.; a throwaway build would replace the live tag and
     the next live restart would run it. Every built image is renamed `e2e1/<key>-<service>:j00`.
  3. Ports: host ports are live + 10000, loopback only.
  4. Subnets: Docker's default address pools are exhausted on this host, so each project names its own subnet
     (default network 10.250.<n>.0/24, extra networks 10.251+.<n>.0/24).
  5. Env: never the live .env.docker / backend/.env. Built from docker.env.example: placeholders get fresh random
     values; live hosts (db2.in, pracsphere.com) become the throwaway PracAuth / PracHub / app URLs; anything else
     that points at a live host is blanked and listed in the review file.
  6. Paths: build contexts and bind mounts become absolute paths into the repository (read-only use).
  7. restart: "no" and no container_name, so nothing outlives the journey or clashes with live names.
"""
from __future__ import annotations

import base64
import os
import json
import pathlib
import re
import secrets
import sys

import yaml

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "PracDevOps" / "backend"))
from app.stacks import CATALOG  # noqa: E402

AUTH_PUBLIC = "http://127.0.0.1:18001"
AUTH_INTERNAL = "http://pracauth-api:8001"
HUB_INTERNAL = "http://prachub-api:8000"
LIVE_HOST = re.compile(r"db2\.in|pracsphere\.com|host\.docker\.internal", re.I)
PLACEHOLDER = re.compile(r"change-?me|^<.*>$|<[^>]+>|replace|your[-_]|xxx", re.I)
OFFSET = 10000
INFRA_IMAGES = ("postgres", "redis", "pgvector", "bitnamilegacy", "minio", "clamav", "nginx", "caddy", "alpine", "node",
                "python", "mongo")


def secret(name: str = "") -> str:
    """Random value. Keys that look like encryption keys get 32 random bytes in url-safe base64 (a valid Fernet key);
    everything else gets url-safe text without '=' (a '%3D' in a database URL breaks alembic's configparser)."""
    if re.search(r"FERNET|ENCRYPT|KEK|PII_KEY|_KEY_B64", name.upper()):
        return base64.urlsafe_b64encode(secrets.token_bytes(32)).decode()
    return secrets.token_urlsafe(32)


def pracauth_env() -> dict[str, str]:
    out = {}
    for line in (HERE / "pracauth.env").read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1)
            out[k] = v
    return out


def firm_a_tenant_id() -> str:
    p = HERE.parent / "evidence" / "pracauth-seed.json"
    return json.loads(p.read_text())["tenants"]["e2e1-firm-a"] if p.exists() else ""


def host_port(spec: str) -> tuple[str, str] | None:
    """'127.0.0.1:${X:-5110}:80' -> ('5110', '80')."""
    s = str(spec)
    m = re.match(r"^(?:(?:127\.0\.0\.1|0\.0\.0\.0|localhost):)?(?:\$\{[A-Z0-9_]+:-(\d+)\}|(\d+)):(\d+)(/\w+)?$", s)
    if not m:
        return None
    return (m.group(1) or m.group(2)), m.group(3) + (m.group(4) or "")


def make(stack, index: int) -> list[str]:
    key = stack.key
    app_dir = ROOT / stack.dir
    src = yaml.safe_load((app_dir / stack.compose).read_text(encoding="utf-8"))
    review: list[str] = []
    for inc in src.pop("include", None) or []:  # e.g. pracROC includes docker-compose.dev.yml (postgres, redis, minio)
        inc_path = inc if isinstance(inc, str) else (inc.get("path") if isinstance(inc.get("path"), str) else inc["path"][0])
        part = yaml.safe_load((app_dir / inc_path).read_text(encoding="utf-8"))
        for sect in ("services", "volumes", "networks"):
            if part.get(sect):
                src.setdefault(sect, {}) or src.update({sect: src.get(sect) or {}})
                src[sect] = {**part[sect], **(src.get(sect) or {})}
    web = (stack.web or 0) + OFFSET if stack.web else None

    nets = src.get("networks") or {}
    live_net_keys = {k for k, v in nets.items() if isinstance(v, dict) and v.get("external")}
    out_nets: dict = {}
    sub2 = 251
    for k, v in nets.items():
        if k in live_net_keys:
            continue
        out_nets[k] = {"ipam": {"config": [{"subnet": f"10.{sub2}.{index}.0/24"}]}}
        sub2 += 1
    out_nets["default"] = {"ipam": {"config": [{"subnet": f"10.250.{index}.0/24"}]}}
    out_nets["e2e1"] = {"external": True, "name": "e2e1-pracsphere"}

    # rule 2: image renames (built services and services re-using a built image)
    rename: dict[str, str] = {}
    for name, sv in (src.get("services") or {}).items():
        if sv.get("build"):
            new = f"e2e1/{key}-{name}:j00"
            if sv.get("image"):
                rename.setdefault(sv["image"], new)
            sv["_new_image"] = rename.get(sv.get("image"), new)

    env_name = f"e2e1-{key}.env"
    services = {}
    for name, sv in (src.get("services") or {}).items():
        sv = dict(sv)
        if sv.get("network_mode"):
            review.append(f"service {name}: network_mode {sv['network_mode']} cannot be isolated; not suitable for a throwaway run")
        new_image = sv.pop("_new_image", None)
        if new_image:
            sv["image"] = new_image
        elif sv.get("image") in rename:
            sv["image"] = rename[sv["image"]]
        elif sv.get("image") and not str(sv["image"]).split("/")[-1].startswith(INFRA_IMAGES):
            review.append(f"service {name}: uses image {sv['image']} without building it (a live tag); rebuild or tag it for e2e1")
        b = sv.get("build")
        if isinstance(b, str):
            sv["build"] = {"context": str((app_dir / b).resolve())}
        elif isinstance(b, dict):
            b = dict(b)
            b["context"] = str((app_dir / b.get("context", ".")).resolve())
            sv["build"] = b
        if "ports" in sv:
            new_ports = []
            for p in sv["ports"]:
                hp = host_port(p)
                if not hp:
                    review.append(f"service {name}: port {p!r} not understood; removed")
                    continue
                new_ports.append(f"127.0.0.1:{int(hp[0]) + OFFSET}:{hp[1]}")
            sv["ports"] = new_ports
        n = sv.get("networks")
        if isinstance(n, list):
            sv["networks"] = ["e2e1" if x in live_net_keys else x for x in n]
        elif isinstance(n, dict):
            sv["networks"] = {("e2e1" if k in live_net_keys else k): v for k, v in n.items()}
        if sv.get("env_file") is not None:
            sv["env_file"] = [env_name]
        vols = []
        for v in sv.get("volumes") or []:
            if isinstance(v, str) and (v.startswith(".") or v.startswith("/") and ":" in v and not v.startswith("/var/run")):
                hostp, rest = v.split(":", 1)
                if hostp.startswith("."):
                    v = f"{(app_dir / hostp).resolve()}:{rest}"
            if isinstance(v, str) and "docker.sock" in v:
                review.append(f"service {name}: mounts the Docker socket ({v}); remove before a throwaway run")
            vols.append(v)
        if "volumes" in sv:
            sv["volumes"] = vols
        sv.pop("container_name", None)
        if "restart" in sv:
            sv["restart"] = "no"
        env = sv.get("environment")
        if isinstance(env, dict):
            for k, v in list(env.items()):
                if isinstance(v, str) and LIVE_HOST.search(v) and "${" not in v:
                    review.append(f"service {name}: environment {k} points at a live host ({v}); override it")
        if sv.get("extra_hosts"):
            review.append(f"service {name}: extra_hosts {sv['extra_hosts']} (reaches the host); check what it calls")
        services[name] = sv

    vols_top = src.get("volumes") or {}
    for k, v in vols_top.items():
        if isinstance(v, dict) and v.get("external"):
            review.append(f"volume {k} is external (a live volume); replace it with a project volume before starting")
    out = {"name": f"e2e1-{key}", "services": services}
    if vols_top:
        out["volumes"] = {k: ({} if isinstance(v, dict) and v.get("external") else v) for k, v in vols_top.items()}
    out["networks"] = out_nets

    header = (f"# GENERATED by make_e2e1_stack.py from {stack.dir}/{stack.compose} (E2E audit 1, J00). Throwaway run only.\n"
              f"# Rules: see make_e2e1_stack.py. Web http://127.0.0.1:{web or '-'}; API alias {key}-api on e2e1-pracsphere.\n"
              f"#   docker compose -p e2e1-{key} -f e2e1-{key}.compose.yml --env-file e2e1-{key}.env up -d --build\n")
    (HERE / f"e2e1-{key}.compose.yml").write_text(header + yaml.safe_dump(out, sort_keys=False, width=140), encoding="utf-8")

    # rule 5: env
    example = next((app_dir / f for f in ("docker.env.example", ".env.docker.example", ".env.example") if (app_dir / f).exists()), None)
    pa = pracauth_env()
    env_lines = [f"# GENERATED throwaway env for e2e1-{key} (git-ignored). From {example.name if example else 'nothing'}."]
    seen: set[str] = set()
    gen: dict[str, str] = {}
    if example:
        for line in example.read_text(encoding="utf-8-sig").splitlines():
            if "=" not in line or line.lstrip().startswith("#"):
                continue
            k, v = line.split("=", 1)
            k, v = k.strip(), v.strip().strip('"').strip("'")
            seen.add(k)
            ku = k.upper()
            if ku == "PRACAUTH_URL" or ku.endswith("_PRACAUTH_URL"):
                v = AUTH_INTERNAL
            elif ku.endswith("ADMIN_KEY") and "PRACAUTH" in ku:
                v = pa["ADMIN_API_KEY"]
            elif ku.endswith("PRACAUTH_TENANT") or ku == "PRACAUTH_TENANT":
                v = "e2e1-firm-a"
            elif ku.endswith("TENANT_ID") and "PRACAUTH" in ku and v:
                v = firm_a_tenant_id()
            elif v and LIVE_HOST.search(v):
                if re.search(r"ISSUER|SIGN_IN|AUTH_ORIGIN|PRACAUTH", ku):
                    v = AUTH_PUBLIC
                elif "HUB" in ku:
                    v = HUB_INTERNAL
                elif re.search(r"API_URL|_API$", ku):
                    v = f"http://{key}-api:8000"
                elif re.search(r"WEB_URL|FRONTEND|PUBLIC|ORIGIN|PORTAL|BASE_URL|APP_URL|SITE_URL", ku) and web:
                    v = f"http://127.0.0.1:{web}"
                else:
                    review.append(f"env {k}: example value points at a live host; blanked")
                    v = ""
            elif v and PLACEHOLDER.search(v) and "://" in v:
                # a URL with a placeholder password: put in the password generated for this file (POSTGRES_PASSWORD etc.)
                pw = next((val for kk, val in gen.items() if re.search(r"(POSTGRES|DB)_PASSWORD$", kk)), None) or next((val for kk, val in gen.items() if "PASSWORD" in kk), secret())
                v = PLACEHOLDER.sub(pw, v, count=1)
            elif v and PLACEHOLDER.search(v):
                v = secret(k)
            elif re.search(r"PASSWORD|SECRET|_KEY$|PEPPER|TOKEN", ku) and not v:
                if re.search(r"SERVICE_KEY|API_KEY|_TOKEN", ku):
                    pass  # issued by another app; set by the journey that needs the link
                else:
                    v = secret(k)
            env_lines.append(f"{k}={v}")
            gen[k] = v
    # ${VAR:-<live host>} defaults in the compose file: give VAR a throwaway value so the live default is never used
    env_keys = {ln.split("=", 1)[0] for ln in env_lines if "=" in ln and not ln.startswith("#")}
    ctext = (app_dir / stack.compose).read_text(encoding="utf-8")
    for var, default in sorted(set(re.findall(r"\$\{([A-Z0-9_]+):-([^}]*)\}", ctext))):
        if LIVE_HOST.search(default) and var not in env_keys:
            vu = var.upper()
            if "host.docker.internal" in default:
                val = "http://127.0.0.1:9"  # a host service (e.g. live Tally): unreachable on purpose; journeys use a mock
            elif re.search(r"ISSUER|SIGN_IN|AUTH_ORIGIN|PRACAUTH", vu):
                val = AUTH_PUBLIC
            elif "HUB" in vu:
                val = HUB_INTERNAL
            elif re.search(r"API_URL|_API$", vu):
                val = f"http://{key}-api:8000"
            elif web:
                val = f"http://127.0.0.1:{web}"
            else:
                val = ""
            env_lines.append(f"{var}={val}")
            env_keys.add(var)
            if "host.docker.internal" in default:
                review.append(f"compose default {var}={default} reaches the host; set to {val or 'blank'} (check)")
    # variables the compose file requires that the example does not list
    for var in sorted(set(re.findall(r"\$\{([A-Z0-9_]+)(?::?[?-])", (app_dir / stack.compose).read_text(encoding="utf-8")))):
        if var not in seen:
            seen.add(var)
            if re.search(r"PASSWORD|SECRET|KEY", var):
                env_lines.append(f"{var}={secret(var)}")
    # Standard PracAuth settings, also when the example only lists them commented out (PracGST: without them the app
    # refuses to start, and its sign-in origin falls back to the LIVE https://auth.db2.in).
    std = {"PRACAUTH_URL": AUTH_INTERNAL, "PRACAUTH_ISSUER": AUTH_PUBLIC, "PRACAUTH_TENANT": "e2e1-firm-a",
           "PRACAUTH_SSO_ORIGIN": AUTH_PUBLIC, "SIGN_IN_ORIGIN": AUTH_PUBLIC}
    if web:
        std["PRACAUTH_RETURN_ORIGINS"] = f"http://127.0.0.1:{web}"
    have = {ln.split("=", 1)[0] for ln in env_lines if "=" in ln and not ln.startswith("#")}
    env_lines += [f"{k}={v}" for k, v in std.items() if k not in have]
    env_lines.append("E2E1_THROWAWAY=true")
    envp = HERE / f"e2e1-{key}.env"
    if not envp.exists() or os.environ.get("E2E1_REGEN_ENV"):  # keep secrets stable across re-generation (volumes hold the old database password)
        envp.write_text("\n".join(env_lines) + "\n", encoding="utf-8")
    (HERE / f"e2e1-{key}.review.txt").write_text(
        f"e2e1-{key}: items to check before starting (generated)\n" + ("\n".join(f"- {r}" for r in review) or "- none") + "\n",
        encoding="utf-8")
    return review


def main(argv: list[str]) -> int:
    skip = {"pracauth", "prachub"}  # hand-written: pracauth.compose.yml, prachub.compose.yml
    names = [s.key for s in CATALOG] if argv == ["--all"] else [a.lower() for a in argv]
    for i, s in enumerate(CATALOG):
        if s.key in names and s.key not in skip:
            r = make(s, i + 3)
            print(f"{s.name:18} subnet 10.250.{i + 3}.0/24 web {(s.web or 0) + OFFSET if s.web else '-':>5}  review items: {len(r)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
