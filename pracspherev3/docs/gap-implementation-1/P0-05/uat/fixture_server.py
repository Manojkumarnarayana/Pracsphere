"""UAT fixture server for gap1 P0-05 (127.0.0.1 only, throwaway data).

Serves on one port:
- /other-origin.html      a web page on another origin that tries to call the Studio API
- /fake-login.html        a fake portal login form (username + password fields) for Studio runs and pracAuto
- /api/agent/*            a mock of PracVault's agent API (contract 8) with UAT jobs only
- /uat/state              what the mock PracVault was told (claims, completes), as an HTML page for screenshots

No real portal, no real PracVault, no real credentials: every value is a UAT-GAP1-P0-05 fixture.
Run: python fixture_server.py <port> <studio_port> <portal_secret> [<https_port> <cert.pem> <key.pem>]

With the HTTPS arguments it also serves the fake login page over TLS (self-signed) on <https_port>; the UAT browser maps
www.mca.gov.in to it with --host-resolver-rules, so the real portal is never contacted.
"""
from __future__ import annotations

import html
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

PORT = int(sys.argv[1])
STUDIO_PORT = int(sys.argv[2])
PORTAL_SECRET = sys.argv[3]
AGENT_TOKEN = "pva_UAT-GAP1-P0-05-agent"

JOBS = {
    "501": {"id": "501", "client_id": 9001, "client_name": "UAT-GAP1-P0-05-client", "portal_type": "mca",
            "portal_label": "UAT-GAP1-P0-05 MCA login", "credential_id": 77, "status": "pending"},
    "502": {"id": "502", "client_id": 9001, "client_name": "UAT-GAP1-P0-05-client", "portal_type": "mca",
            "portal_label": "UAT-GAP1-P0-05 MCA login 2", "credential_id": 77, "status": "pending"},
    "503": {"id": "503", "client_id": 9001, "client_name": "UAT-GAP1-P0-05-client", "portal_type": "mca",
            "portal_label": "UAT-GAP1-P0-05 MCA login 3", "credential_id": 77, "status": "pending"},
}
STATE = {"claims": [], "completes": [], "foreign_calls": []}

FAKE_LOGIN = """<!doctype html><html><head><meta charset="utf-8"><title>UAT fake portal login</title>
<style>body{font-family:system-ui;margin:40px} label{display:block;margin:12px 0}</style></head>
<body><h1>UAT-GAP1-P0-05 fake portal login (local fixture, not a government site)</h1>
<label>User name <input name="userName" id="userName"></label>
<label>Password <input name="password" id="password" type="password"></label>
<label>Captcha <input name="captcha" id="captcha"></label>
<button type="button">Login</button></body></html>"""

OTHER_ORIGIN = """<!doctype html><html><head><meta charset="utf-8"><title>UAT other origin</title>
<style>body{font-family:system-ui;margin:40px} pre{background:#f1f5f9;padding:12px}</style></head>
<body><h1>A web page on another origin (127.0.0.1:%(port)d) calling the Studio API</h1>
<pre id="out">running...</pre>
<script>
const api = "http://127.0.0.1:%(studio)d/api/automations";
async function attempt(label, init) {
  try { const r = await fetch(api, init); return label + ": HTTP " + r.status + " (readable!)"; }
  catch (e) { return label + ": refused by the browser (" + e.name + ": " + e.message + ")"; }
}
(async () => {
  const lines = [];
  lines.push(await attempt("GET without token", {}));
  lines.push(await attempt("GET with a guessed X-Studio-Token", {headers: {"X-Studio-Token": "guess"}}));
  lines.push(await attempt("POST create automation", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({name: "evil"})}));
  document.getElementById("out").textContent = lines.join("\\n");
  document.body.setAttribute("data-done", "1");
})();
</script></body></html>"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):  # quiet
        pass

    def _send(self, code, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else (body if isinstance(body, str) else json.dumps(body)).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "X-Prac-Agent-Token, Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_OPTIONS(self):
        self._send(204, b"")

    def _authed(self):
        return self.headers.get("X-Prac-Agent-Token") == AGENT_TOKEN

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/fake-login.html":
            return self._send(200, FAKE_LOGIN, "text/html; charset=utf-8")
        if path == "/other-origin.html":
            return self._send(200, OTHER_ORIGIN % {"port": PORT, "studio": STUDIO_PORT}, "text/html; charset=utf-8")
        if path == "/uat/state.json":
            return self._send(200, STATE)
        if path == "/uat/state":
            rows = "".join(
                f"<tr><td>{html.escape(c['job'])}</td><td>{html.escape(c['status'])}</td><td>{html.escape(c['result_note'])}</td></tr>"
                for c in STATE["completes"]
            ) or "<tr><td colspan=3>no job was reported</td></tr>"
            jobs = "".join(f"<tr><td>{j['id']}</td><td>{html.escape(j['status'])}</td></tr>" for j in JOBS.values())
            page = (f"<!doctype html><html><head><meta charset='utf-8'><title>Mock PracVault state</title>"
                    f"<style>body{{font-family:system-ui;margin:40px}} td,th{{border:1px solid #cbd5e1;padding:6px 10px}}"
                    f"table{{border-collapse:collapse;margin-bottom:24px}}</style></head><body>"
                    f"<h1>Mock PracVault (UAT fixture): job outcomes reported by the agents</h1>"
                    f"<h2>Jobs</h2><table><tr><th>Job</th><th>Status</th></tr>{jobs}</table>"
                    f"<h2>POST /complete calls</h2><table><tr><th>Job</th><th>Reported status</th><th>Note</th></tr>{rows}</table>"
                    f"</body></html>")
            return self._send(200, page, "text/html; charset=utf-8")
        if path == "/api/agent/me":
            if not self._authed():
                return self._send(401, {"detail": "bad token"})
            return self._send(200, {"user": {"id": 1, "name": "UAT-GAP1-P0-05 agent"}, "token": {"expires_at": None}})
        if path == "/api/agent/portal-jobs":
            if not self._authed():
                return self._send(401, {"detail": "bad token"})
            return self._send(200, {"jobs": [j for j in JOBS.values() if j["status"] == "pending"]})
        return self._send(404, {"detail": "not found"})

    def do_POST(self):
        path = urlparse(self.path).path
        length = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(length) or b"{}")
        parts = path.strip("/").split("/")
        if len(parts) == 5 and parts[:3] == ["api", "agent", "portal-jobs"] and self._authed():
            job = JOBS.get(parts[3])
            if not job:
                return self._send(404, {"detail": "no job"})
            if parts[4] == "claim":
                if job["status"] != "pending":
                    return self._send(409, {"detail": f"Job is {job['status']}, not pending"})
                job["status"] = "claimed"
                STATE["claims"].append(job["id"])
                return self._send(200, {"job": job, "url": f"https://www.mca.gov.in/uat-gap1-p0-05/{job['id']}",
                                        "username": "UAT-GAP1-P0-05-user", "password": PORTAL_SECRET})
            if parts[4] == "complete":
                if job["status"] != "claimed":
                    return self._send(409, {"detail": f"Job is {job['status']}, not claimed"})
                job["status"] = body.get("status", "?")
                STATE["completes"].append({"job": job["id"], "status": job["status"], "result_note": body.get("result_note", "")})
                return self._send(200, {"status": job["status"]})
        return self._send(401 if not self._authed() else 404, {"detail": "refused"})


class PortalHandler(Handler):
    """HTTPS stand-in for www.mca.gov.in: the fake login page for every GET, nothing else."""

    def do_GET(self):
        return self._send(200, FAKE_LOGIN, "text/html; charset=utf-8")

    def do_POST(self):
        return self._send(403, {"detail": "fixture: nothing is ever submitted"})


if __name__ == "__main__":
    import ssl
    import threading

    if len(sys.argv) >= 7:
        https = ThreadingHTTPServer(("127.0.0.1", int(sys.argv[4])), PortalHandler)
        tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.load_cert_chain(sys.argv[5], sys.argv[6])
        https.socket = tls.wrap_socket(https.socket, server_side=True)
        threading.Thread(target=https.serve_forever, daemon=True).start()
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
