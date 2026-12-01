# 06 - Integrations

## 1. Coding agents (side A)
| Agent | Capture | Recall | v1 status |
|---|---|---|---|
| Claude Code | native hooks: `SessionStart`, `UserPromptSubmit`, `PostToolUse`, `Stop`, `SessionEnd` -> `pracmem hook claude_code <event>`; installed by `pracmem install claude_code` into the user's `settings.json` | `SessionStart` hook prints the context block; MCP server `pracmem mcp` | full |
| Codex (OpenAI) | transcript import (`pracmem import codex`) until its hook interface is confirmed (Q-04) | MCP server (Codex supports MCP) | MCP + import |
| PracAgent Lite | transcript import if its session logs are readable (Q-04) | MCP server if supported | to confirm |
| Others (Gemini CLI, Copilot, OpenCode) | import or MCP `remember` | MCP | later |

Hook entries call the CLI by absolute path of its venv Python on Windows (claude-mem notes PATH problems with hooks
on Windows), for example:
`D:\pracspherev3\pracSI\pracMEM\cli\.venv\Scripts\python.exe -m pracmem_cli hook claude_code PostToolUse`.

The developer runs `pracmem install`; it shows the exact change to the agent config and asks before writing.
Agents building pracMEM never install hooks themselves (AGENT.md).

## 2. pracAI (required)
PracMEM uses pracAI for every model, embedding and PII step. Calls go through `services/pracai_client.py` with
pracMEM's service key.

| Need | pracAI route today | Change needed in pracAI (record in pracAI spec 06; do not edit pracAI from here) |
|---|---|---|
| Redaction with tokens for a service caller | `/api/redact/preview` is member-only and returns placeholders, not tokens | New service route, e.g. `POST /api/redact` (scope `redact`): `{text, known_entities[], data_class, purpose, store_in_vault: true}` -> `{redacted, tokens[{placeholder, token, mask, kind}], personal_found}` |
| Store identifiers | `POST /api/vault/tokens` (`vault_write`) | none |
| Compress events | `POST /api/tasks/{task_key}/run` (`tasks`) | Seed tasks `mem_compress_events` and `mem_summarise_session` (input and output schemas from spec 02 CMP-01, CMP-03), allowed for all four classes |
| Embeddings | none for service callers (embeddings happen inside knowledge ingestion) | New service route `POST /api/embed` (scope `embed`, local models only, runs recorded) |
| Delete tokens on erasure | `DELETE /api/vault/tokens/{token}` (`vault_write`, own) | none |

Until these exist, pracMEM can run with a DEV-ONLY local redactor and the pracAI `fake` model in tests, the same
way pracMDOCR used a local vault before pracAI's vault existed. The dev-only path MUST refuse to start when
`APP_ENV=production`.

## 3. Business apps and pracSI apps (side B)
| Caller | Call | Example |
|---|---|---|
| PracROC | `POST /api/events` (`events`) | `app_event` `roc.filing.done` `{form, srn token, filed_on, company party}` |
| PracFinance | `POST /api/events`; `POST /api/context/pack` (`context`) | client preference noted at invoicing; pack shown in the client side panel |
| PracWorkOS | `POST /api/events` for checklist items completed with a note; `POST /api/context/pack` per work order | |
| PracDraftDesk | `POST /api/context/pack` (`context`) before drafting, passed to pracAI `draft_from_facts` as context | |
| pracAgentChromeEX, pracBrowser | `POST /api/events` with run results (status, SRN token, challan) | |
| pracAI | `POST /api/context/pack` when a task run names `memory: {party_id, matter_ref}` (future pracAI option) | |

Apps own their records; pracMEM holds memory about them. An app MUST send identifiers as vault tokens; plain
identifiers are tokenised (PRV-04) and the event is flagged `untokenised_input` in the audit row.

## 4. Platform
- **PracAuth:** app key `pracmem`, grant `app:pracmem:<level>`; hosted sign-in for the UI and for `pracmem login`
  (device or loopback flow, Q-05).
- **PracHub:** party ids and names (for redaction `known_entities`), `party.updated|merged|archived` events,
  activity events from the outbox.
- **PracVault:** not used; memory is not a document store.
