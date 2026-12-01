# Domain glossary

| Term | Meaning in pracMCP |
| --- | --- |
| MCP | Model Context Protocol: JSON-RPC methods `initialize`, `ping`, `tools/list`, `tools/call` |
| Streamable HTTP (stateless) | Transport used: `POST /api/mcp`, JSON responses, no SSE stream, no session id |
| Gateway | pracMCP itself: one endpoint agents connect to; forwards calls to app upstreams |
| Upstream | A Prac* app that serves its own `/api/mcp` (row in `upstreams`, discovered via its manifest) |
| Contract 9 | PLATFORM-CONTRACTS rule for how an app serves MCP tools (`docs/mcp-contract.md`) |
| `prac_mcp` SDK | `sdk/prac_mcp`: `McpServer`, `ToolError`; copied into an app's `app/vendor/prac_mcp/` |
| Gateway tool name | `<app_key>__<tool>` (double underscore); app tool names may not contain `__` |
| Agent connection | A named, revocable link for one agent, owned by one person (`agent_connections`) |
| `pmcp_` key | Connection key the agent sends as Bearer; only its SHA-256 is stored |
| Connection sign-in | Separate PracAuth session created for a connection (status `pending_sign_in` -> `active`) |
| Caller | Resolved identity for a request: person, token, roles, limits |
| Limits | A connection's ceiling: max data class, allow_write, apps list, model location |
| Data class | `public` < `internal` < `client_confidential` < `personal_sensitive` (SUITE-CONTRACTS s3) |
| Ceiling | Lower of the connection's and the app's max data class; tools above it are hidden |
| Model location | `external` (provider model) or `local`; personal_sensitive only for local, set by an admin |
| readOnlyHint / destructiveHint | Tool annotations; non-read-only is a write; destructive tools never offered (v1) |
| min_level | `_meta["pracsphere/min_level"]`: lowest app level (`viewer`, `member`, ...) that may run a tool |
| bridge_only | `_meta["pracsphere/bridge_only"]`: tool hidden from the model, callable by a client plugin (e.g. PracSIVault credential passes) |
| `app:<key>:<level>` | PracAuth grant role; pracMCP needs `app:pracmcp`, each upstream checks its own |
| Tool call log | `tool_calls`: who, which tool, data class, write flag, arg keys + digest, outcome, duration, size |
| Outcome | `ok`, `tool_error`, `denied`, `upstream_error`, `rate_limited` |
| X-Prac-Via / X-Prac-Agent | Headers pracMCP adds to upstream calls (via pracmcp; connection name) |
| Connector engine | PracROC's OAuth MCP connector ActionService, reused for pracMCP callers (system client `system:pracmcp`) |
