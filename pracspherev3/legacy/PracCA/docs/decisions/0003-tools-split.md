# ADR-0003: Tools split (pybackend + tools SPA; subset via Go proxy)

## Context

Practice tools (PDF/OCR/GST/banking/…) have different runtime needs (Python libs, long jobs) than the Go CRM API. Embedding everything in Go would bloat the API and couple release cycles.

## Decision

- **Primary tools stack:** `PracWebTools/pybackend` (FastAPI `:8100`) + `PracWebTools/toolsFrontend` (Vite `:4000`).
- **Catalog SoT:** `PracWebTools/toolsFrontend/src/data/toolsRegistry.ts` (125 active; 41 `backendRequired: true`).
- **CRM embedding:** only a **subset** is proxied through the Go API (`internal/toolproxy` → `TOOLS_API_URL`) — historically OCR, SBI, GSTR-1, invoice extract.
- Tools UI may also call pybackend **directly** via Vite proxy when standalone.

## Consequences

- Most registry tools are frontend-only until pybackend + optional toolproxy coverage exists.
- Extending CRM-embedded tools requires both pybackend routes and `toolproxy` allowlisting.
- See `docs/modules/tools.md`.
