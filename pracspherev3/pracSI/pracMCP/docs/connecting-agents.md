# Connecting an agent

For managed confidential-office work, use the [private office relay contract](api-reference.md) and [deployment approvals](setup.md). The model base is MCP `/api/v1`, with the person's `pmcp_` connection and mandatory client/purpose context, `stream=false`, `n=1`. Existing generic agent configurations do not automatically become a managed office runner. PracAgent Lite's bounded office integration and full-record tool registration remain separate phases.

1. PracMCP > Connections > New connection. Choose where the agent's model runs, the highest data class, whether
   writes are allowed, and which apps. Copy the key (`pmcp_...`, shown once).
2. Click **Sign in this connection**. PracSphere sign-in asks you to confirm; that sign-in becomes the agent's own
   session (signing out of the browser does not stop the agent; revoking the connection does).
3. Configure the agent with the MCP address and the key. The agent's first call should be `pracmcp__list_apps`.

## PracAgent Lite (`%LOCALAPPDATA%\pracagentlite\config.yaml`)
```yaml
mcp_servers:
  pracsphere:
    url: https://mcp.db2.in/api/mcp
    headers:
      Authorization: "Bearer pmcp_..."
    timeout: 120
```

## Claude Code
```
claude mcp add --transport http pracsphere https://mcp.db2.in/api/mcp --header "Authorization: Bearer pmcp_..."
```

## Codex (`~/.codex/config.toml`)
```toml
[mcp_servers.pracsphere]
url = "https://mcp.db2.in/api/mcp"
bearer_token_env_var = "PRACMCP_KEY"
```

## When something stops
| Error | Meaning | Fix |
|---|---|---|
| `connection_needs_sign_in` | the PracAuth session ended (signed out, password changed, expired) | Connections > Sign in again |
| `connection_expired` | the sign-in period (days) is over | Sign in again |
| `invalid_agent_key` | wrong, rotated or revoked key | use the current key or create a connection |
| 403 `app_access_denied` | the person has no PracMCP member access any more | ask an admin |
| tool error `data_class` / `write_not_allowed` | the connection's limits | change the limits, if right |
