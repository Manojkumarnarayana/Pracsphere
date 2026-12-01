sudo nano /etc/systemd/system/pracsphere-web.service

[Unit]
Description=PracSphere Website
After=network.target

[Service]
Type=simple
User=pracsphereadmin
WorkingDirectory=/home/pracsphereadmin/pracspherev3/pracSphere

ExecStart=/usr/bin/pnpm start

Restart=always
RestartSec=5

Environment=NODE_ENV=production
Environment=PATH=/usr/local/bin:/usr/bin:/bin


[Install]
WantedBy=multi-user.target
# Save with Ctrl+O, Enter, then Ctrl+X.

# to Run
sudo systemctl daemon-reload
sudo systemctl enable pracsphere-web.service
sudo systemctl start pracsphere-web.service

# to Check
sudo systemctl status pracsphere-web.service

# to restart the services
sudo systemctl restart pracsphere-web.service


# to restart all services
ls -lah ~ | grep -Ei 'restart|service|client|website|start'

# =====================================================================
# PracCA - RETIRED 2026-10-26, moved to legacy/PracCA. Docker stack removed; stop and disable the systemd units below if still installed.
# PracCA (staff CRM on :5181 + Go API on :8000)
# =====================================================================
# Unit files live in the repo: legacy/PracCA/deploy/systemd/
#   pracca-backend.service   -> PracCA/backend/bin/pracca-api (cwd PracCA/backend, reads backend/.env)
#   pracca-frontend.service  -> pnpm start (vite preview on 0.0.0.0:5181, proxies /api + /health)
#
# 502 Bad Gateway on http://187.127.165.54:5181/api/... means the vite preview is up but the
# Go API is not listening where frontend/.env VITE_DEV_API_PROXY points (default localhost:8000).

# One-time install (if a hand-made unit already runs vite preview on 5181, stop/disable it first)
sudo cp ~/pracspherev3/legacy/PracCA/deploy/systemd/pracca-backend.service /etc/systemd/system/
sudo cp ~/pracspherev3/legacy/PracCA/deploy/systemd/pracca-frontend.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable pracca-backend.service pracca-frontend.service

# Deploy / redeploy (git pull -> go build -> pnpm build -> restart both -> health check)
~/pracspherev3/legacy/PracCA/scripts/deploy-server.sh
~/pracspherev3/legacy/PracCA/scripts/deploy-server.sh --no-pull   # rebuild without pulling

# Backend only (git pull -> go build -> restart -> status)
~/pracspherev3/legacy/PracCA/backend/build.sh
~/pracspherev3/legacy/PracCA/backend/build.sh --no-pull

# to Check
sudo systemctl status pracca-backend.service pracca-frontend.service
curl -s http://127.0.0.1:8000/ready      # API directly
curl -s http://127.0.0.1:5181/health     # through the vite preview proxy (502 = API unreachable)
sudo journalctl -u pracca-backend.service -n 50 --no-pager

# to restart the services
sudo systemctl restart pracca-backend.service
sudo systemctl restart pracca-frontend.service

# Config that must agree (restart the frontend after editing .env — vite reads it only at start)
grep ^APP_PORT           ~/pracspherev3/legacy/PracCA/backend/.env    # blank = 8000
grep VITE_DEV_API_PROXY  ~/pracspherev3/legacy/PracCA/frontend/.env   # must be http://localhost:<APP_PORT>


# =====================================================================
# PracSupport (Vite dev server on :5175 + FastAPI/uvicorn on :8200)
# =====================================================================
# Units were hand-installed on the server (not in the repo):
#   pracsupport-backend.service   -> backend/.venv uvicorn app.main:app on 0.0.0.0:8200 --reload
#   pracsupport-frontend.service  -> Vite DEV server on 0.0.0.0:5175 (serves the working tree, no dist)
#
# Because both services run in watch/reload mode, plain source edits go live after a
# git pull without any restart; the scripts restart anyway so dependency, .env and
# vite.config.ts changes are always picked up.

# Deploy / redeploy (git pull -> deps -> typecheck -> restart both -> health check)
~/pracspherev3/PracSupport/scripts/deploy-server.sh
~/pracspherev3/PracSupport/scripts/deploy-server.sh --no-pull   # refresh without pulling

# Backend only (git pull -> pip install -> restart -> health check)
~/pracspherev3/PracSupport/scripts/build-backend.sh
~/pracspherev3/PracSupport/scripts/build-backend.sh --no-pull

# Frontend only (git pull -> npm install -> typecheck -> restart -> verify)
~/pracspherev3/PracSupport/scripts/build-frontend.sh
~/pracspherev3/PracSupport/scripts/build-frontend.sh --no-pull

# to Check
sudo systemctl status pracsupport-backend.service pracsupport-frontend.service
curl -s http://127.0.0.1:8200/api/v1/health   # API directly
curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:5175/   # Vite dev server
sudo journalctl -u pracsupport-backend.service -n 50 --no-pager

# to restart the services
sudo systemctl restart pracsupport-backend.service
sudo systemctl restart pracsupport-frontend.service
