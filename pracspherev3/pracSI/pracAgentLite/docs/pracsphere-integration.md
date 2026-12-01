# Pracsphere integration

Source: `PRACAGENTLITE.md`, `plugins/pracsphere-vault/README.md`, `../SUITE-CONTRACTS.md` section 6.

## 1. Prac* apps through pracMCP
- One MCP server in config (`mcp_servers.pracsphere`) pointing at pracMCP `/api/mcp` with the person's `pmcp_` key.
- Tools appear as `<app>__<tool>` (`pracroc__find_companies`, `pracworkos__list_jobs`, ...). Start with
  `pracmcp__list_apps`. pracMCP applies the connection's data-class, write and level policy and logs every call;
  each app checks its own grant. Which apps have tools: `../pracMCP/docs/tools-by-app.md`.
- The `pracsphere-apps` skill prefers these tools and falls back to raw API calls only for an app with no MCP tools.

## 2. Portal logins: PracSIVault
`pracsphere-vault` plugin, all on the person's pracMCP connection:
1. `vault_find_credentials` → `pracsivault__find_credentials`
2. `vault_request_credential` → `pracsivault__request_credential_use` (sensitive actions wait for approval)
3. `vault_check_request` → `pracsivault__check_credential_request`
4. `vault_sign_in_portal` / `vault_queue_browser_job` → pracBrowser `sign_in_session` / `queue_job`; pracBrowser
   redeems the pass at the login form
5. `vault_report_result` → `pracsivault__report_credential_use`

## 3. Browser work
- **pracBrowser** (unattended, read-only: status checks, downloads) through pracMCP; results above
  `MCP_MAX_DATA_CLASS` are withheld.
- **pracAgentChromeEX** (form filling in the person's own logged-in Chrome, person present): no direct tool yet;
  `gov-portal-work` sends this work there.

## 4. Skills and memory: pracAiSync
pracAiSync knows the agent kind `pracagentlite`. When the system is connected, its `pracaisync` CLI installs the
pracskills plan into the skills folder (keeps local edits, sends proposals back), relays memory to pracMEM and writes
a vault directory (metadata only). Not connected yet.

## 5. Not used
- PracVault (the PracSphere vault) is never read by pracSI apps or this agent for logins.
- PracSIVault's old service-key route (`on_behalf_of`) is off unless `AGENT_SERVICE_REQUESTS=true`.
