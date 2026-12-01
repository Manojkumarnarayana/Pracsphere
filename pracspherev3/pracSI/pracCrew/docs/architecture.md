# Architecture

PracCrew has five processes in Docker (`docker-compose.yml`): `db` (PostgreSQL 16), `migrate` (Alembic, runs once),
`api` (FastAPI, on the `pracsphere` network as `praccrew-api`), `worker` (`python -m app.worker`, the crew's work loop),
`outbox` (`python -m app.events --loop`, activity events to PracHub) and `web` (nginx serving the Vite build, proxying
`/api` to `api`).

## The work loop
The API never calls a model. Giving work, answering, approving or resuming writes a row in `crew_jobs`. The worker
claims a due job (`FOR UPDATE SKIP LOCKED`, respecting the firm's model concurrency), leases it for 20 minutes (a
heartbeat thread extends the lease every minute while a round runs) and runs `engine.tick()`. A tick does at most one
model round (spec 05): gates, recovery, pending calls, model round, dispatch, next. All state is committed before each
network call and read again after it, so a cancel or a pause during a long round wins, and a crash loses nothing.

```
 assignment queued ─► tick ─► gates ─► recover ─► pending calls? ─yes─► run reads / approved writes ─┐
                                                       │no                                             │
                                                       ▼                                               ▼
                                     model round via pracMCP relay ─► record calls ─► dispatch ─► waiting_for_human
                                                                                         │            or in_review
                                                                                         └────────► next tick
```

## Identity and access
A crew member has its own pracMCP connection (`pmcp_` key) created and signed in by its supervisor. pracMCP holds the
supervisor's PracAuth session for that connection and rechecks the person, the grants and the connection limits on
every call; each app checks its own grant again. PracCrew narrows further: the member's tool patterns, the assignment's
data class, the write policy, and human-step names (spec 05, SEC-01..02). Audit rows and PracHub events name the crew
member and carry `on_behalf_of`; they never say the supervisor acted.

## Model
pracMCP's `POST /api/v1/chat/completions` relays to pracAI's OpenAI-compatible chat with function tools. Each member
has a model (`model_location`): `local` = pracAI's local model (Qwen on llama.cpp), or `provider` = an API model
registered in pracAI (Claude, OpenAI), named in `model_name`. The round sends `context.data_class` (the assignment's)
and `model`. pracMCP sends a local connection's chats as personal_sensitive (local models only) and an external
connection's at its ceiling or higher; pracAI checks the purpose (its consent register), the parties the person may see,
and routes by class: API models get placeholders instead of identifiers and `pii:` tokens, need the provider's DPA and
no-training flags, and client_confidential needs the firm setting. PracCrew sends `max_tokens` (env `MODEL_MAX_TOKENS`),
temperature 0, at most `MAX_TOOLS_PER_ROUND` app tools plus the built-ins.

## Data
Tables in `docs/data-model.md`. The transcript is append-only; tool results are kept in full (up to 50,000 characters)
as evidence and truncated to 6,000 for the model. The sweeper purges transcripts, tool arguments and results and
evidence text `retention_days` after the work closes.
