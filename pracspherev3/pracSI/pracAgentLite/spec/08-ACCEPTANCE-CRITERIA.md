# 08 Acceptance criteria

1. `setup-pracagent.ps1` then `activate.ps1` and `pracagent setup` complete on the Windows host; the data folder is
   `%LOCALAPPDATA%\pracagentlite`.
2. `python -c "import run_agent, model_tools, toolsets"` succeeds in the activated environment.
3. With `mcp_servers.pracsphere` set to a person's `pmcp_` key, `pracmcp__list_apps` returns the apps that person
   may use, and nothing more.
4. A tool result containing a PAN, Aadhaar, GSTIN, bank account or valid card number reaches the model masked.
5. `vault_find_credentials` returns ids and masks only; no password appears in the transcript or logs.
6. A sensitive vault action waits for approval; `vault_check_request` shows the state.
7. `vault_sign_in_portal` signs a pracBrowser session in without the pass ever appearing in model context; the run
   stops for CAPTCHA/OTP.
8. A portal skill run stops before final Submit/Pay and states what the person must do.
9. The agent introduces itself as PracAgent Lite.
10. `PracSIVault/backend/tests/test_pracagent_bridge.py` passes.
