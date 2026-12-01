# Status and known gaps (2026-11-03)

## Done
- Slimmed from upstream 717447e (2026-11-02): desktop app, TUI, dashboard, most platforms, providers and media
  plugins removed (`PRACAGENTLITE.md`).
- Core modules removed by mistake restored unchanged (tools/, tui_gateway/, utils.py, toolsets.py, uv.lock and more).
- Pracsphere skills (pracsphere-apps, gov-portal-work, tender-work) and plugins (pracsphere-pii, pracsphere-vault).
- Vault plugin moved onto pracMCP and the person's own connection (2026-11-03).
- Docs set added (CLAUDE.md, AGENT.md, spec/, ai-context/, docs/) on 2026-11-03.

## Gaps
- First smoke run 2026-11-04 (gap1 P0-09): one-shot CLI on Python 3.14 against a stub of pracAI's local model server worked. Findings: dependencies in `pyproject.toml` are pinned only for `python_version >= '3.14'`, so a 3.13 venv installs almost nothing (use 3.14, as `setup-pracagent.ps1` does); PracAgent needs a model with at least 64K context; the gateway's cold start can exceed the one-shot 60 s deadline on the first run. Still untested: interactive setup, MCP connection and vault flow.
- No tests in this folder (upstream tests removed); only PracSIVault's bridge test covers the vault client.
- No ports, deployment or Docker plan; upstream compose file unchanged (Q-01, Q-06).
- Model route (Q-04): default is now pracAI's local model server; open points (no pracAI chat endpoint, 64K context) in spec/09.
- `SOUL.md` empty (Q-08). Coding skills still present (Q-09). `package.json` Node leftovers (Q-03).
- One unresolved import was dropped with its plugin (`tools/xai_video_tools.py`); others sit inside functions or try
  blocks (`PRACAGENTLITE.md`).
- gap1 P0-06 (2026-11-04): `cli-config.yaml.example` defaults to the local model server run for pracAI (`provider: custom`,
  `http://127.0.0.1:8363/v1`, `qwen2.5-7b-instruct-q4_k_m`) instead of OpenRouter. Still open for Sai (Q-04): exception to "pracAI is the
  only service that calls a model", or a pracAI OpenAI-compatible facade. The folder is allowlisted in `check-ai-routing.py`.

## Desktop (2026-11-05)
Written, not yet compiled or run on Windows. UI tested against a mock agent only. See `desktop/CLAUDE.md` known gaps.
