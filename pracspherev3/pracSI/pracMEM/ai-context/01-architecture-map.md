# 01 - Architecture map

```
developer machine                              pracMEM (8350 API, 8352 worker, 6351 DB)            pracAI (8360)
-----------------                              ----------------------------------------            -------------
Claude Code hooks ─► pracmem hook ─(excludes,  POST /api/events ─► event_inbox (encrypted)
                     <private>, secrets,               │                    │
                     excerpt)  ─► spool on fail        ▼                    ▼ worker: redact ───────► /api/redact (new), /api/vault/tokens
                                               events (redacted) ─► worker: compress ─────────────► /api/tasks/mem_compress_events/run
Claude Code ◄─ SessionStart stdout ◄────────── /api/context/session-start      │
Claude Code ◄─ pracmem mcp (stdio) ◄─────────── /api/search, /timeline,  observations ─► worker: embed ► /api/embed (new, local only)
                                                /observations/batch-get       │
business apps ─► POST /api/events (app_event)                                 ├─► summaries ◄── worker: summarise ► /api/tasks/mem_summarise_session/run
business apps ◄─ POST /api/context/pack ◄─────────────────────────────────────┘
PracHub ─► /api/events/party                     admin UI (5351 dev / 5350 web): Spaces, Timeline, Search, Review,
                                                 Context preview, Capture setup, Settings, Audit
```

Folders (planned): `backend/app/{routers,services,models}`, `backend/app/worker.py`, `frontend/src`, `cli/pracmem_cli`.
