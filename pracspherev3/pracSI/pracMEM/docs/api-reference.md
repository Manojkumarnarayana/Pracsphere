# API reference

> **Planned — not yet built; derived from `spec/`.** pracMEM has no backend, frontend or CLI code yet (spec v0.1, 2026-11-02). If this page and the spec disagree, the spec wins.

Contract: `spec/04-API-SURFACE.md` (full tables, auth per route, error codes). All routes under `/api`. Auth:
PracAuth bearer with `app:pracmem:<level>` (viewer, member, manager, admin) within the caller's spaces; service
callers use `X-Prac-Service-Key` + `X-Prac-Tenant` with a scope; the CLI uses a developer token. Errors:
`detail={"code","message"}`.

| Group | Routes |
|---|---|
| Platform | `GET /api/health`, `GET /api/manifest`, `/api/auth/exchange|refresh|logout`, `GET /api/auth/me`, `GET /api/audit` |
| Capture | `POST /api/sessions`, `POST /api/sessions/{id}/end`, `POST /api/events` (max 100 per batch, 202), `POST /api/spaces/{id}/notes`, `POST /api/remember`, `GET /api/capture/config`, `POST /api/capture/doctor` |
| Memory | `POST /api/search`, `GET /api/timeline`, `POST /api/observations/batch-get` (max 50), `GET|PATCH|DELETE /api/observations/{id}`, `POST /api/observations/{id}/confirm|reject`, `GET /api/sessions[/{id}]` |
| Context | `GET /api/context/session-start`, `POST /api/context/pack`, `GET /api/context/requests` |
| Spaces, review, settings | `/api/spaces` (+ archive, members, setup), `/api/review` (+ done, retry, discard), `/api/settings`, `/api/legal-holds`, `/api/parties/{party_id}/data|erase`, `/api/dev-tokens` |
| Service events | `POST /api/events/party` (PracHub) |

Service scopes: `capture`, `events`, `recall` (up to `client_confidential`), `recall.sensitive` (up to
`personal_sensitive`), `context`.

## CLI (`pracmem`)
`login`, `logout`, `install <agent>`, `uninstall <agent>`, `hook <agent> <event>`, `flush`, `doctor`,
`import <agent> <path>`, `mcp`, `forget <id>`. `install` shows the diff and asks before writing.

## MCP tools
`search`, `timeline`, `get_observations` (max 20), `remember` (`decision` or `fact`).
