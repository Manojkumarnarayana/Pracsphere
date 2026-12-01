# Testing

```powershell
cd D:\pracspherev3\pracSI\pracCrew\backend; .\.venv\Scripts\python -m pytest -q        # SQLite
$env:TEST_DATABASE_URL="postgresql+psycopg://user@127.0.0.1:6311/praccrew_test"; .\.venv\Scripts\python -m pytest -q   # PostgreSQL
cd D:\pracspherev3\pracSI\pracCrew\backend; .\.venv\Scripts\alembic check
cd D:\pracspherev3\pracSI\pracCrew\frontend; npm run build; npm test
```

- `tests/fake_mcp.py`: in-process pracMCP with tools, a connection key, the office `me` route and a **scripted model**
  (`mcp.script = [call(...), text(...), lambda body: ..., 503]`). Steps that need the ids PracCrew gave earlier calls use
  `mcp.last_call_id(body, tool)`.
- `tests/test_crew.py`: registry, the loop, approvals bound to arguments, rejection, injection, human-step filtering,
  crash recovery of writes, backoff, sign-in, kill switch, limits, text-only escalation, repeat guard, evidence rules,
  Crew Lead split, key secrecy, JSON import, dashboard and MCP tools, retention purge (spec 08 maps each to IDs).
- `tests/test_review_fixes.py`: regression tests for the independent review of 2026-11-20.
- `worker.run_once()` runs every due tick until the queue is empty; a finished script answers 503, so the loop backs off.

Visual QA: run the dev stack (`docs/setup.md`) and walk the screens in `docs/design-screens/README.md`.
