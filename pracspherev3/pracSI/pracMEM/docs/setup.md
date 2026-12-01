# Setup

> **Planned — not yet built; derived from `spec/`.** pracMEM has no backend, frontend or CLI code yet (spec v0.1, 2026-11-02). If this page and the spec disagree, the spec wins.

Planned steps (ai-context/03, suggested build slices):

1. Sai decides the blocking items: Q-00 (pracAI route; re-check after the 2026-11-03 decision to keep pracAI),
   Q-01 ports, Q-02 app key `pracmem` in PracAuth and URL.
2. Scaffold from `_apptemplate` (backend, worker, frontend, Docker, platform tables), PostgreSQL image
   `pgvector/pgvector:pg16`.
3. Wire the design system: copy `tokens.css`, `theme.ts`, `components.css`, `shell.css` and `src/shell` from
   `pracappsdesign` (as the template does) and run `python pracappsdesign/scripts/sync.py check`.
4. Build `cli/` with its own venv. Developers then run:
   ```powershell
   cd D:\pracspherev3\pracSI\pracMEM\cli; .\.venv\Scripts\python.exe -m pracmem_cli login
   cd D:\pracspherev3\pracSI\pracMEM\cli; .\.venv\Scripts\python.exe -m pracmem_cli install claude_code   # shows the diff, asks first
   ```
   Hooks call the venv Python by absolute path (NFR-11). Agents building pracMEM never install hooks themselves.
5. Register service keys for business apps (scopes in `api-reference.md`).

Secrets (`STORAGE_KEYS`, DB password, service keys) go only in `backend/.env` / `.env.docker` (git-ignored).
