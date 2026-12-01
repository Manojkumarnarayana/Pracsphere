# 03 - Data Model

PostgreSQL 16 (with the pgvector extension, proposed in Q-03), SQLAlchemy 2 models in `backend/app/models/`,
migrations in `backend/alembic/versions/`. Primary keys are UUID v4. Timestamps are `timestamptz` (UTC). Every
tenant-owned table has `tenant_id` (PracAuth tenant id) and every query filters by it. `tenant_id IS NULL` marks
system rows (local providers, system tasks, public collections). Money: totals `NUMERIC(18,2)` INR; per-run and
per-token cost `NUMERIC(18,6)` INR (decision D-09).

Built (migrations `0001` platform, `0002` domain, 2026-10-30): `providers`, `models`, `routing_policies`,
`tenant_settings`, `vault_items`, `vault_access_log`, `vault_key_rotations`, `tasks`, `task_versions`, `runs`,
`run_attempts`, `usage_daily`, `jobs` (+ platform `users`, `audit_logs`, `outbox_events`). As built: array columns are
JSON (portable to SQLite tests); `usage_daily` is keyed by `model_key` and keeps cost at `NUMERIC(18,6)` so totals equal
the sum of runs; `runs.result_enc` holds an async run's restored result, encrypted; `jobs.payload_enc` holds its input,
encrypted, until the run ends; `task_versions.expected_seconds` decides async. Generated column list:
`docs/data-model.md`.

Built 2026-10-31 (migration `0003`): `collections` (+ `description`, `party_label`; no `embedding_model_id`, no
stored counts), `kb_documents` (+ `fmt`, `filename`, `pages`, `content` = extracted text, `file_enc` = uploaded PDF
encrypted with the vault keys, `extracted_at` as a fourth checklist step, `embed_mode` `vector|skipped`,
`embedding_model`, `step_errors`, `queued_steps`), `kb_chunks` (`embedding` JSON list instead of `vector(1024)` and
`terms` JSON term counts instead of `tsvector`, until pgvector, Q-03), `purposes` (+ `updated_by/at`; `retention_days`
NULL = tenant default), `consents` (+ `party_label`, `created_at`), `tenant_setup_items`. Still **planned**:
`legal_holds`.

## Tables

| Table | Key columns | Notes |
|---|---|---|
| `providers` | id, tenant_id (null = system), key (unique per tenant), kind (`local_openai`/`ollama`/`anthropic`/`openai`), base_url, is_external, api_key_token (`pii:<uuid>`, nullable), has_dpa, no_training_agreement, enabled, timeout_s, max_concurrency, last_health jsonb, created_at, updated_at | `is_external` derived and stored; local kinds on a non-private address count as external |
| `models` | id, provider_id FK, model_name, display_name, context_tokens, capabilities text[] (`chat`, `json_mode`, `embedding`), licence, quantisation, embedding_dims (nullable), price_in_per_mtok, price_out_per_mtok NUMERIC(18,6), price_currency (`INR`/`USD`), enabled | UNIQUE(provider_id, model_name) |
| `routing_policies` | tenant_id, data_class, local_only bool, preferred_model_ids uuid[] (ordered), updated_by, updated_at | PK(tenant_id, data_class); can only restrict the suite table |
| `tenant_settings` | tenant_id PK, allow_external_for_confidential (default false), consent_enforcement (`enforce`/`warn`), monthly_token_budget, monthly_cost_cap_inr NUMERIC(18,2), usd_inr_rate NUMERIC(18,6), retention_days_default (90), playground_enabled, updated_by, updated_at | |
| `vault_items` | id (the token uuid), tenant_id, kind, ciphertext (nullable: null for Aadhaar and after delete), last4, mask, fingerprint (HMAC-SHA256, unique per tenant+kind), key_id, party_id (nullable, indexed), purpose, source_app, source_ref, created_by, created_at, expires_at, deleted_at | token string is `pii:<id>` |
| `vault_access_log` | id, ts, tenant_id, actor_kind (`user`/`service`), actor_id, source_app, token_ids uuid[], kinds text[], purpose, reason, job_ref, run_id, mode (`masked`/`full`), ip | append-only; no FK so history survives deletes |
| `vault_key_rotations` | id, tenant_id (null = all), new_key_id, started_by, started_at, total, rewrapped, finished_at, status | progress for the UI checklist |
| `tasks` | id, tenant_id (null = system), task_key, title, description, copied_from_version_id, current_version_id FK, is_active, created_at, updated_at | UNIQUE(tenant_id, task_key) |
| `task_versions` | id, task_id FK, version_no, status (`draft`/`published`/`superseded`), system_prompt, user_template, input_schema jsonb, output_schema jsonb, allowed_data_classes text[], min_data_class, preferred_model_ids uuid[], temperature, max_output_tokens, max_retries, timeout_s, examples jsonb, published_by, published_at, created_at | immutable once published; UNIQUE(task_id, version_no) |
| `runs` | id, tenant_id, kind (`task`/`extract`/`ask`/`embed`/`provider_test`), task_key, task_version_id, source_app, actor_kind, actor_id, data_class, data_class_defaulted, purpose, party_ids uuid[], status, routing jsonb, provider_id, model_id, external, redaction_counts jsonb, attempts_count, tokens_in, tokens_out, latency_ms, cost_inr NUMERIC(18,6), prompt_redacted text, output_redacted text, output_valid, warnings jsonb, error_code, callback_url, created_at, finished_at, retain_until, text_purged_at | indexes on (tenant_id, created_at), (tenant_id, source_app), GIN on party_ids |
| `run_attempts` | id, run_id FK, n, model_id, provider_id, outcome (`ok`/`timeout`/`http_error`/`schema_invalid`/`refused`), validation_errors jsonb, tokens_in, tokens_out, latency_ms, created_at | |
| `usage_daily` | tenant_id, day (date, Asia/Kolkata), source_app, model_id, external, runs, tokens_in, tokens_out, cost_inr NUMERIC(18,2) | PK(tenant_id, day, source_app, model_id); upserted at run end |
| `collections` | id, tenant_id (null = system), key, name, data_class, party_id, embedding_model_id, retention_days, doc_count, chunk_count, created_by, created_at | UNIQUE(tenant_id, key) |
| `kb_documents` | id, collection_id FK, tenant_id, title, source_app, source_ref, data_class, sha256, chars, chunked_at, embedded_at, indexed_at, last_error, created_at, retain_until | ingestion checklist = the three `*_at` columns |
| `kb_chunks` | id, document_id FK, collection_id, tenant_id, ord, heading_path, page_ref, text, token_count, embedding vector(1024), tsv tsvector | HNSW index on embedding (cosine); GIN on tsv |
| `purposes` | tenant_id, code, label, basis (`consent`/`legitimate_use`), retention_days, description, is_active | PK(tenant_id, code); seeded from the suite list |
| `consents` | id, tenant_id, party_id, purpose_code, basis, evidence_ref, given_at, withdrawn_at, recorded_by, notes | index (tenant_id, party_id, purpose_code) |
| `legal_holds` | id, tenant_id, party_id, reason, set_by, set_at, released_at | blocks CNS-05/06 deletion for the party |
| `tenant_setup_items` | tenant_id, item_key, done_at, done_by, note | the Settings checklist (any order) |
| `jobs` | id, tenant_id, kind (`run_async`/`kb_ingest`/`vault_rewrap`/`retention_purge`/`usage_rollup`), payload jsonb, status (`queued`/`running`/`done`/`failed`), run_after, attempts, locked_by, locked_at, last_error, created_at | worker takes rows with `FOR UPDATE SKIP LOCKED` |
| `users` | (built) id, pracauth_user_id, email, display_name, level, tenant_id, last_seen_at | platform |
| `audit_logs` | (built) id, ts, tenant_id, user_id, username, action, entity_type, entity_id, detail, ip | platform; no FK |
| `outbox` | (built) id, event_id, payload jsonb, created_at, sent_at, attempts, last_error | platform; drained by `app.events` |

## Enumerations
- `data_class`: `public` < `internal` < `client_confidential` < `personal_sensitive` (ordered by restrictiveness).
- `vault kind`: see VLT-01. Kinds allowed for full reveal by default: all except `aadhaar` (mask only) and `api_key`
  (gateway only, never revealed through the API).
- `run.status`: `queued`, `running`, `succeeded`, `failed`, `blocked_by_policy`, `cancelled`.
- `purpose code`: CNS-01 list; tenants may add codes.

## JSON shapes
- `routing` (on runs): `{effective_class, defaulted, candidates: [{model_id, provider_key, external, allowed, reason}], chosen_model_id}`.
- `redaction_counts`: `{"PAN": 2, "PERSON": 3, "BANK": 1}` (counts only; never values).
- `examples` (task versions): `[{name, input, expected_output, data_class}]`.
