# PracCrew - project summary (for AI sessions)

**What**: PracSphere's crew of autonomous AI agents (pracSI suite). People give a crew member (ROC, GST, TDS,
Income-tax, Drafting, Crew Lead, Custom) an assignment for a PracHub client; the worker runs it unattended through
pracMCP (tools) and pracAI's local model (pracMCP relay), ticking a checklist with evidence, asking people in "Needs you",
and sending the result for maker-checker review. It never changes another app without a person's approval of the exact
arguments, never does human steps (captcha, OTP, DSC, submit, pay), and is always audited as the crew member.

**Stack**: backend FastAPI + SQLAlchemy 2 + Pydantic v2 + Alembic, PostgreSQL 16 in Docker, SQLite for dev/tests;
API **8310**, worker process `python -m app.worker`. Frontend Vite + React 19 + TypeScript + Ant Design 6 + TanStack Query,
PracSphere `AppShell`, dev **5311**, Docker web **5310**, DB **6311**, dev fake stack **8314**. Sign-in: PracAuth only,
grant `app:praccrew:<level>`.

**Commands** (from `pracSI/pracCrew/`): see `CLAUDE.md`.

**Modules**: crew registry and connections - assignments and checklist - the work loop (engine + worker) - Needs you -
review - dashboard, settings, kill switch - read-only MCP tools.

**Most important caveats**: (1) every gate is in code (`services/policy.py`, `services/engine.py`), never in the prompt;
(2) never hold a transaction across a model or tool call, and never re-send a write whose outcome is unknown;
(3) the connection key never leaves the database in clear and must be signed in by the member's supervisor.

**Where to look**: `CLAUDE.md`, `AGENT.md`, `spec/05-AGENT-SAFETY-RULES.md`, `docs/architecture.md`, `pracappsdesign/DESIGN.md`.
