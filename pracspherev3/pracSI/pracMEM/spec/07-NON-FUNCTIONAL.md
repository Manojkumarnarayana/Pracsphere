# 07 - Non-Functional Requirements

| ID | Requirement |
|---|---|
| NFR-01 | Hook budget: `pracmem hook` returns within 300 ms at p95 for `UserPromptSubmit` and `PostToolUse` on this host (i5-11400F), including Python start-up. The HTTP post uses a 250 ms timeout; on timeout the event is spooled. `SessionStart` may take up to 2 s (it fetches context); on timeout it prints nothing and spools. |
| NFR-02 | The hook path imports only the standard library and `httpx`. Cold start is measured in CI; above 200 ms the test fails. |
| NFR-03 | Event intake: 50 events/s sustained per tenant; batches of 100 within 500 ms. |
| NFR-04 | Search: p95 under 300 ms for 200,000 observations per tenant with pgvector HNSW and GIN full-text. |
| NFR-05 | Compression lag: on the CPU-only host, a 20-event batch is compressed within 5 minutes when the local model is idle. Compression is background work and never on the hook path. |
| NFR-06 | Sizes: event payload max 16 KB after client trimming; observation body max 1,200 characters; session-start context default 6,000 characters; context pack max 20,000. |
| NFR-07 | Retention defaults: raw events 7 days, dev observations 730 days, party and matter observations 90 days after close or archive, context request log 90 days. |
| NFR-08 | Rate limits: 600 events/min per developer token, 1,200/min per service key, 120 searches/min per caller (429 `rate_limited`). |
| NFR-09 | Availability: if pracMEM is down, agents and apps keep working. Hooks spool; apps treat a failed context pack as empty. |
| NFR-10 | If pracAI is down, capture continues (`pending_redaction`) and recall works on existing observations. |
| NFR-11 | Windows: hooks use absolute venv paths; CLI paths handle `D:\` drive letters and mixed separators; spool and cache live in `%USERPROFILE%\.pracmem`. |
| NFR-12 | Backups follow the app's PostgreSQL backup routine; `event_inbox` is excluded from backups (short-lived, encrypted raw text). |
| NFR-13 | Observability: `/api/health` reports pracAI reachability, queue depth per job kind, oldest `pending_redaction` age. |
