# Client portal — production deployment

This guide describes how to expose **only** the Pracsphere client portal to the public internet while keeping the staff CRM private.

## Architecture

```text
Internet
  │
  ▼
Nginx (portal.pracsphere.com)
  ├── Static files  →  clientPortal/dist
  ├── /api/portal/* →  backend (127.0.0.1 only)
  └── /health       →  backend

Private network / VPN / Tailscale / Cloudflare Access
  │
  ▼
Staff CRM (frontend/)  →  /api/organisations/* and all other staff APIs
```

| Surface | Public? | Examples |
|---------|---------|----------|
| Client portal UI | Yes | `https://portal.pracsphere.com` |
| Portal API | Yes | `/api/portal/*` |
| Health | Yes | `/health` |
| Staff CRM UI | **No** | `frontend` dev server or internal host |
| Staff / admin APIs | **No** | `/api/organisations/*`, `/api/clients/*`, `/api/admin/*`, … |

## 1. Build the client portal

```bash
cd clientPortal
pnpm install
pnpm build
```

Output: `clientPortal/dist/`

Deploy `dist/` to the server, e.g. `/var/www/pracsphere/client-portal/dist`.

### Production environment

For same-origin deployment (recommended), leave `VITE_API_URL` **empty** at build time so the app calls `/api/portal/...` on the same host:

```bash
# clientPortal/.env.production (optional — empty API URL = same origin)
VITE_API_URL=
VITE_PORTAL_USE_MOCK=false
```

Set the portal login URL in the staff CRM when creating credentials:

```bash
# backend/.env (used when emailing portal credentials)
CLIENT_PORTAL_URL=https://portal.pracsphere.com/login
```

## 2. Run the backend (not public)

The Go API must listen on **localhost** (or a private interface), not `0.0.0.0` on a public-facing server.

```bash
cd backend
# .env
APP_PORT=8000
APP_ENV=production
JWTKEY=<strong-random-secret>
DB_URL=<postgres-connection-string>

# CORS: same-origin portal does not need broad origins.
# If the browser origin is always https://portal.pracsphere.com, you can omit or set:
# ALLOWED_ORIGINS=https://portal.pracsphere.com
```

Run with systemd, Docker, or a process manager. Example bind (if your `cmd/api` listens on all interfaces, use firewall rules or reverse-proxy-only binding):

- Nginx → `127.0.0.1:8000`
- Firewall: deny inbound `8000` from the internet

Verify locally on the server:

```bash
curl -s http://127.0.0.1:8000/health
curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:8000/api/organisations/1/portal-access
# Staff route should work on localhost; Nginx blocks it publicly.
```

## 3. Nginx (public edge)

Sample config: [`nginx/portal.pracsphere.com.conf`](./nginx/portal.pracsphere.com.conf)

Copy helper snippet:

```bash
sudo cp deploy/client-portal/nginx/portal.pracsphere.com.conf /etc/nginx/sites-available/
sudo ln -sf /etc/nginx/sites-available/portal.pracsphere.com.conf /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
```

Optional shared proxy headers snippet: [`nginx/pracsphere-proxy-headers.conf`](./nginx/pracsphere-proxy-headers.conf)

### What the config does

| Feature | Detail |
|---------|--------|
| Static SPA | Serves `clientPortal/dist`, `try_files` → `index.html` |
| Portal API | Proxies `/api/portal/*` to backend |
| Health | Proxies `GET /health` |
| Block staff APIs | Returns `403` for `/api/organisations/`, `/api/admin/`, `/api/employees/`, `/api/settings/`, `/api/clients/`, `/api/internal/`, and any other `/api/*` except portal |
| Rate limits | Login: 5 req/min/IP; tickets: 30 req/min/IP (edge; backend also rate-limits login) |
| Security headers | `X-Frame-Options`, `X-Content-Type-Options`, `Referrer-Policy`, `CSP`, `Permissions-Policy` |
| Upload limit | `client_max_body_size 32m` for document uploads |

### TLS

Use Let's Encrypt (certbot) or your provider. The sample config includes HTTP → HTTPS redirect and placeholder certificate paths.

## 4. Keep the staff CRM private

Do **not** publish the main `frontend/` build to the same public domain.

| Access method | Use case |
|---------------|----------|
| Office LAN | Bind CRM to internal IP; no public DNS |
| VPN / Tailscale | Reach CRM host on private IP |
| Cloudflare Access / Zero Trust | Protect staff UI + staff API hostname |
| SSH tunnel | Development / emergency access |

Staff CRM can proxy **all** `/api/*` routes to the backend on the private network. Only the public Nginx vhost should expose `/api/portal/*`.

## 5. CORS recommendation

**Preferred:** Serve portal UI and portal API on the **same origin** (`https://portal.pracsphere.com`). The browser sends same-origin requests; Nginx routes `/api/portal/*` to the backend. No CORS headers required.

**If API is on a different host** (not recommended for this project):

1. Set `ALLOWED_ORIGINS=https://portal.pracsphere.com` on the backend.
2. Enable the commented CORS headers in the Nginx portal API `location`.
3. Do **not** use `*` with credentials.

Never allow staff CRM origins on a publicly reachable staff API without additional network controls.

## 6. Checklist before go-live

- [ ] `clientPortal` built with `VITE_PORTAL_USE_MOCK=false`
- [ ] `dist/` deployed; SPA loads at `https://portal.pracsphere.com`
- [ ] `GET /health` returns OK through Nginx
- [ ] Portal login works (`POST /api/portal/auth/login`)
- [ ] `GET https://portal.pracsphere.com/api/organisations/1/clients` returns **403**
- [ ] Backend port not reachable from the internet
- [ ] Staff CRM **not** on a public URL
- [ ] `JWTKEY` and database credentials are production secrets
- [ ] TLS certificate valid; HSTS enabled (optional: `add_header Strict-Transport-Security`)

## 7. Local development (reference)

```bash
cd clientPortal
pnpm install
pnpm dev
```

Default: http://localhost:5302 with Vite proxying `/api` and `/health` to the backend.

See [`clientPortal/README.MD`](../../clientPortal/README.MD) for environment variables and routes.

## Production warning

> **Expose only `clientPortal` and `/api/portal/*` (plus `/health`) on the public internet.**  
> Do **not** expose the main CRM frontend (`frontend/`) or staff/admin API paths. Those belong on a private network with VPN, Tailscale, Cloudflare Access, or equivalent controls.
