# Setup

## Prerequisites (Windows host)
- Python 3.13 (`python --version`), Node 22+ (`node --version`).
- Tesseract 5 at `C:\Program Files\Tesseract-OCR` (installed: 5.5.0, languages `eng`, `osd`). Check:
  `& "C:\Program Files\Tesseract-OCR\tesseract.exe" --list-langs`. Not used by the scaffold; needed when the worker is built.
- PracAuth reachable for sign-in (local 8001 or `https://auth.db2.in`).

## Backend
```powershell
cd D:\pracspherev3\pracSI\pracMDOCR\backend
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
Copy-Item .env.example .env          # then edit; never commit .env
.\.venv\Scripts\alembic upgrade head
.\.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8370
```
`GET http://127.0.0.1:8370/api/health` and `/api/manifest` answer without sign-in.

Settings (`backend/.env`, names in `app/config.py`): identity (`APP_KEY=pracmdocr`, `WEB_URL`, `API_URL`),
`DATABASE_URL`, PracAuth (`PRACAUTH_URL`, `PRACAUTH_ISSUER`, `PRACAUTH_TENANT`, `PRACAUTH_TENANT_ID`, `SIGN_IN_ORIGIN`),
PracHub (`HUB_URL`, `HUB_SERVICE_KEY`), incoming `SERVICE_KEYS`, and the planned OCR settings (`STORAGE_DIR`,
`STORAGE_KEYS`, `TESSERACT_CMD`, `OCR_LANGUAGES`, `RENDER_DPI`, `MAX_FILE_MB`, `MAX_PAGES`, `RETENTION_DAYS_DEFAULT`,
`WORKER_HEALTH_PORT`, `PRACAI_URL`, `PRACAI_SERVICE_KEY`, `WEBHOOK_KEYS`).

## Frontend
```powershell
cd D:\pracspherev3\pracSI\pracMDOCR\frontend
npm install
npm run dev                           # http://127.0.0.1:5371, /api proxied to 8370
```
Override ports in `frontend/.env.local` with `VITE_DEV_PORT` / `VITE_API_TARGET` only for experiments; the assigned
ports are fixed by `pracSI/SUITE-CONTRACTS.md`.

## Docker
```powershell
cd D:\pracspherev3\pracSI\pracMDOCR
Copy-Item docker.env.example .env.docker   # fill in; git-ignored
docker network create pracsphere            # once per host, if missing
docker compose up -d --build                # web 127.0.0.1:5370, db 127.0.0.1:6371
```

## OCR stack (built 2026-10-30)
- `requirements.txt` has `pypdfium2`, `Pillow`, `numpy`, `regex`, `cryptography` (licences in
  `ai-context/04-decisions-log.md`). Tesseract 5 is called as a subprocess at `TESSERACT_CMD`.
- Generate `STORAGE_KEYS` with `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`
  and put it in `backend/.env` (never in `.env.example`). Uploads answer 503 `storage_not_configured` without it.
- Worker: `.\.venv\Scripts\python -m app.worker` (health JSON on 127.0.0.1:8372), started by hand; never as a
  scheduled task. `--once` processes what is due and exits.
- Vault: `VAULT_MODE=pracai` (default; needs `PRACAI_URL` and `PRACAI_SERVICE_KEY`) or `VAULT_MODE=local_dev` (DEV
  ONLY interim, Q-17). The pracAI vault is built (2026-10-30). Issue the key in pracAI:
  `cd ..\..\pracAI\backend; .\.venv\Scripts\python -m app.service_auth new pracmdocr extract tasks vault_write vault_reveal.pan vault_reveal.din vault_reveal.email vault_reveal.phone vault_reveal.date_of_birth vault_reveal.aadhaar`,
  add the printed entry to pracAI's `SERVICE_KEYS`, put the key in this app's `PRACAI_SERVICE_KEY`. Both apps must see
  the same tenant id (this app sends `X-Prac-Tenant` = the job's tenant). Run pracAI on 8360 (its `docs/setup.md`) and
  this API on 8370. Reveals are logged in pracAI's `vault_access_log` with the reviewer's e-mail as `on_behalf_of`.
- Still to do: Dockerfile `apt-get install -y tesseract-ocr tesseract-ocr-eng` (+ `-hin` if Q-01 says so) and the
  `ocr-worker` service in docker-compose.

## Run without PracAuth/PracHub (dev only)
Git Bash, from `backend/` (the dev data lives in the git-ignored `data/dev/`):
```bash
mkdir -p data/dev && python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())" > data/dev/storage.key
export DATABASE_URL=sqlite:///./data/dev/pracmdocr.db STORAGE_DIR=./data/dev/storage STORAGE_KEYS=$(cat data/dev/storage.key)
export VAULT_MODE=local_dev PRACAUTH_URL=http://127.0.0.1:8990 PRACAUTH_ISSUER=http://127.0.0.1:8990 PRACAUTH_TENANT=acme
export SIGN_IN_ORIGIN=http://127.0.0.1:8990 HUB_URL=http://127.0.0.1:8991 HUB_SERVICE_KEY=hub-key-for-tests
.venv/Scripts/alembic upgrade head
.venv/Scripts/python tools/dev_stack.py &                          # fake PracAuth 8990 + PracHub 8991
.venv/Scripts/python -m uvicorn app.main:app --host 127.0.0.1 --port 8370 &
.venv/Scripts/python -m app.worker &
(cd ../frontend && npm run dev)                                     # http://127.0.0.1:5371, pick a demo user
```
Smoke test with screenshots: `cd frontend; python e2e/smoke.py D:/tmp/pracmdocr-shots`. Stop every process afterwards
(on Windows check 5371, 8370, 8372, 8990, 8991 with `Get-NetTCPConnection`).
