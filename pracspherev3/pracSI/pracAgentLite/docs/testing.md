# Testing

Upstream tests were removed in the slimming (`PRACAGENTLITE.md`). Current checks:

| Check | Command |
|---|---|
| Core imports resolve | `cd D:\pracspherev3\pracSI\pracAgentLite; .\activate.ps1; python -c "import run_agent, model_tools, toolsets"` |
| Upstream lint checks | `cd D:\pracspherev3\pracSI\pracAgentLite; .\activate.ps1; python scripts/check` |
| Vault plugin client against PracSIVault | `cd D:\pracspherev3\pracSI\PracSIVault\backend; .\.venv\Scripts\python -m pytest -q tests/test_pracagent_bridge.py` |

## Manual acceptance (spec 08)
1. `pracmcp__list_apps` lists only the person's apps.
2. Paste a fictional PAN, GSTIN and Aadhaar into a file, have the agent read it: the model sees masks.
3. Vault flow on a mock portal with pracBrowser: no password in the transcript; run pauses for CAPTCHA/OTP.
4. A portal or tender skill stops before Submit/Pay.

Use fictional data only. A local Pracsphere test set is open (Q-10).

## Desktop
`cd desktop\src-tauri; cargo test` (Rust shell), `cd desktop\ui; npm test` (UI), `py -3.13 desktop\tools\mock_agent.py` for UI work without the agent.
