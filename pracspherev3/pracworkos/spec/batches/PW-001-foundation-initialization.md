# PW-001 — Foundation Initialization

## Status

Scaffolded.

## Scope

- Python + FastAPI backend application bootstrapping.
- Versioned `/api/v1` routing.
- Backend health endpoint.
- CORS for local Vite development.
- React + Vite + TypeScript provider/router foundation.
- TanStack Query foundation.
- Axios API client foundation.
- Ant Design foundation.
- Expo Router mobile foundation.
- Shared OpenAPI contract direction.

## Architecture Rule

The backend is authoritative for business rules.

Both frontends consume the same backend API.

## Acceptance Criteria

- `GET /api/v1/health` returns HTTP 200.
- FastAPI docs are available at `/docs`.
- Web frontend starts using Vite.
- Web frontend can call the backend health endpoint.
- Expo frontend has a valid root route.
- Existing feature/module folders remain intact.
