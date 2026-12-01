# Data model

> **Planned — not yet built; derived from `spec/`.** pracMEM has no backend, frontend or CLI code yet (spec v0.1, 2026-11-02). If this page and the spec disagree, the spec wins.

Contract: `spec/03-DATA-MODEL.md`. PostgreSQL 16 + pgvector, SQLAlchemy 2, Alembic from the first migration;
SQLite in tests. Platform tables (`audit_log`, `outbox`, `service_keys`, `app_settings`) come from
`_apptemplate`. Every tenant table has `tenant_id` and `created_at`; ids are UUIDs; timestamps UTC.

| Table | Purpose |
|---|---|
| `spaces` | a memory scope: `dev_repo`, `dev_app`, `party`, `matter`, `firm`; class, retention, review mode, capture rules, legal hold |
| `space_members` | PracAuth subject + level per space |
| `dev_tokens` | CLI tokens per developer machine (refresh hash only) |
| `sessions` | one agent / app / UI session; `UNIQUE(tenant_id, source, external_id)` |
| `events` | redacted captured events; state `pending_redaction` to `compressed`; `UNIQUE(tenant_id, client_event_id)` |
| `event_inbox` | raw text, MultiFernet-encrypted, deleted once redacted; never returned by any API |
| `observations` | typed memory items (`decision`, `change`, `fix`, `feature`, `discovery`, `fact`, `preference`, `status`, `note`); status `live`, `held`, `rejected`, `superseded`; embedding vector(1024) (HNSW) and tsvector (GIN) |
| `observation_history` | edits, confirm, reject, supersede, pin, done |
| `summaries` | one per session: request, done, learned, open items, next steps |
| `compress_batches` | worker batches and their pracAI run ids |
| `context_requests` | log of every context block given out (90 days) |
| `review_items` | review queue (observations, failed batches, pending redaction) |
| `jobs` | worker queue |
| `legal_holds` | per space or party |

Rules: an observation's class is at least its space's and every source event's; `entities` hold party refs and
vault tokens with masks only; `retain_until` follows space retention (spec 03 section 3).
