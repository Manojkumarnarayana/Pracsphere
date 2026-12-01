# Architecture

> **Planned — not yet built; derived from `spec/`.** pracMEM has no backend, frontend or CLI code yet (spec v0.1, 2026-11-02). If this page and the spec disagree, the spec wins.

PracMEM records work sessions and app events, turns them into short typed **observations**, and hands the relevant
ones back as context. One app, two sides: **A. developer memory** (coding agents) and **B. practice memory**
(Prac* business apps and staff). Stack per the root rules: Python FastAPI backend + worker, Vite + React + TS admin
UI, its own PostgreSQL 16 with pgvector, PracAuth sign-in. Detail: `ai-context/01-architecture-map.md`, spec 01-06.

## Parts (planned)
| Part | Where | Role |
|---|---|---|
| API | `backend/app` (FastAPI) | capture, memory, context, spaces, review, settings routes (`api-reference.md`) |
| Worker | `backend/app/worker.py` | jobs: redact, compress, summarise, embed, purge, erase, hub_event (`jobs` table, `FOR UPDATE SKIP LOCKED`) |
| Database | PostgreSQL 16 + pgvector | `data-model.md` |
| Admin UI | `frontend/` (Vite) | 8 screens (`design-screens/README.md`) |
| CLI + MCP | `cli/pracmem_cli` | `pracmem` hook command, spool, `install`, `doctor`, `import`, stdio MCP server |

## Flow
```
capture (CLI hook / app event / staff note) -> client-side drop + <private> + secret mask + excerpt
  -> POST /api/events -> event_inbox (encrypted raw) -> worker: redact to vault tokens -> delete inbox row
  -> worker: compress to observations + session summaries -> embed (local only) -> delete raw event
recall: /api/context/session-start (side A), MCP search/timeline/get_observations, /api/context/pack (side B)
```
The order of these steps is fixed by spec 05 section 1.

## Dependencies
| Service | Use |
|---|---|
| PracAuth | staff sign-in (hosted), grant `app:pracmem:<level>`, CLI developer tokens |
| pracAI | redaction, compression and summary tasks, embeddings (spec 06 section 2; three pracAI changes needed) |
| PracSIVault | vault tokens for identifiers (README note of 2026-11-02) |
| PracHub | party master; `party.updated|merged|archived` events |
| Business apps | send `app_event`s, ask for context packs |

pracMEM never calls a model itself; every model call goes through one client module
(`services/pracai_client.py`, acceptance test 23).

## Note on pracAI
The README and spec 09 Q-00 (2026-11-02) say pracAI was removed and mark the build as blocked. On 2026-11-03 Sai
kept pracAI as the shared AI engine (`pracSI/pracAI` is in the repo), so the pracAI design in spec 06 may stand.
Q-00 must be re-confirmed before building (see spec 09).

## Ports (proposed, Q-01, not in PORTS.md)
web 5350, Vite dev 5351, API 8350, worker 8352, DB 6351. URL `mem.db2.in` (proposed, Q-02).
