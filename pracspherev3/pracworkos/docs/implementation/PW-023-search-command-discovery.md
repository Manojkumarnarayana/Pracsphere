# PW-023 — Global Search, Command Palette & Discovery

Implemented:

- PostgreSQL Search Document projection
- PostgreSQL full-text GIN index
- bounded partial-text fallback
- permission-safe candidate resolution
- owning-domain title/status/preview authority
- Search Projection Registry
- durable Search Index queue
- bounded index worker foundation
- UPSERT / DELETE indexing hooks
- Saved Searches
- private Search History
- hashed Search Telemetry
- Recent Records
- frequent Command usage
- Command Registry
- global navigation commands
- workspace-aware Quick Create commands
- command discovery/ranking
- Suggestions API
- globally mounted Ctrl/Cmd+K palette
- `/` palette shortcut
- record/command/quick-create result groups
- mobile palette treatment
- PostgreSQL migration
- backend tests
- structural verifier

Migration:

`20260926_0020_search_discovery`

Apply:

```powershell
cd backend
python -m alembic upgrade head
```

Important:

Search Documents are derived indexes only.

Every visible record result is re-resolved through the canonical owning-domain permission resolver before being returned.

Domain Search projection providers are intentionally owner-controlled. Record types without a provider are not guessed/indexed by the generic Search module.

Next:

PW-024 — Notifications, Automation & Event-Driven Workflows: Domain Events, Outbox/Inbox, Scheduler, Notifications, Reminders, Automation Runs, Retry & Dead-Letter Handling.
