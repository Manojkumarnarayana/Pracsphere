# pracMCP Specification Index

Status: **v0.1** (2026-11-02). First slice built (B), rest planned (PL). Scope root: `pracSI/pracMCP/`.

pracMCP is the single MCP gateway between AI agents (PracAgent Lite, Claude Code, Codex, any MCP client) and the
PracSphere apps. An agent connects once; it sees the tools of every app the person it acts for can use, named
`<app_key>__<tool>`, filtered by data class and write limits, and every call is logged. pracMCP holds no business
logic and no app service keys: each app serves its own tools (contract 9) and checks the person's own grant.

Shared rules: repo-root `CLAUDE.md`, `PLATFORM-CONTRACTS.md` (contract 9 is defined there and in
`docs/mcp-contract.md`), `pracSI/SUITE-CONTRACTS.md`.

| File | Content |
|---|---|
| 01-PRODUCT-OVERVIEW | purpose, who calls, scope, out of scope |
| 02-FUNCTIONAL-REQUIREMENTS | requirements with IDs and status |
| 03-DATA-MODEL | tables |
| 04-API-SURFACE | MCP endpoint and console routes |
| 05-SECURITY-MODEL | identities, sessions, data-class policy, threats |
| 06-INTEGRATIONS | PracAuth, the apps, pracAgentLite, PracHub |
| 07-NON-FUNCTIONAL | limits, timings |
| 08-ACCEPTANCE-CRITERIA | tests that prove it |
| 09-OPEN-QUESTIONS | undecided items |

IDs: `GW` gateway, `CON` connections, `POL` policy, `UP` upstream apps, `LOG` call log, `UI` screens, `SDK` app SDK.
Status: B built, P partial, PL planned. Language: RFC 2119.
