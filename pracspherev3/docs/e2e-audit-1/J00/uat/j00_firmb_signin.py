#!/usr/bin/env python3
r"""E2E audit 1 (J00): firm-B staff sign-in to the throwaway PracHub through the firm-B hosted page (localhost:18003,
profile "multi"), then check firm B sees only its own party. Re-runnable.

    cd D:\pracspherev3; python docs\e2e-audit-1\J00\uat\j00_firmb_signin.py
"""
import json, pathlib, re, urllib.parse
from playwright.sync_api import sync_playwright

HUB = "http://127.0.0.1:15930"
HERE = pathlib.Path(__file__).resolve().parent
PW = next(l.split("=", 1)[1].strip() for l in (HERE.parent / "env" / "accounts.env").read_text().splitlines() if l.startswith("E2E1_PASSWORD="))
out = {}
with sync_playwright() as p:
    b = p.chromium.launch(); page = b.new_context(viewport={"width": 1440, "height": 900}).new_page()
    page.goto("http://localhost:18003/login?return_to=" + urllib.parse.quote(HUB + "/login"), wait_until="networkidle")
    page.fill("#email", "admin@firm-b.e2e1.test"); page.fill("#pw", PW); page.click("button[type=submit]")
    page.wait_for_url(re.compile(re.escape(HUB)), timeout=20000); page.wait_for_load_state("networkidle"); page.wait_for_timeout(1500)
    page.goto(HUB + "/parties", wait_until="networkidle"); page.wait_for_timeout(1500)
    out["firm-b admin /parties"] = page.inner_text("body")[:600]
    page.screenshot(path=str(HERE / "screenshots" / "j00-firm-b-admin-parties.png"))
    b.close()
(HERE.parent / "evidence" / "smoke-firmb.json").write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1)[:800])
