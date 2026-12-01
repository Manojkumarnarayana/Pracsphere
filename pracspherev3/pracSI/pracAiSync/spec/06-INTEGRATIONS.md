# 06 - Integrations

| App | Call | Status |
|---|---|---|
| pracskills | read files under `SKILLS_ROOT` (Docker: `../pracskills` mounted read-only at `/skills`) | built |
| pracMEM | `POST /api/events` (scope `capture`), `POST /api/context/pack` (scope `context`, body `{space, data_class_ceiling, purpose, requester, format: markdown}` -> `{text}`) | pracMEM not built yet; the relay holds events until it exists. Ask pracMEM to accept `source` values `claude_code|codex|pracagentlite` and `format: markdown` on packs |
| PracSIVault | `GET /api/agent/items?on_behalf_of=` (scope `agent`) | built in the vault (2026-11-02) |
| PracSIVault -> here | `POST /api/events/vault` (scope `vault_events`) on grant revoke/change, item change/archive, offboarding | to add in PracSIVault (Q-04) |
| PracAuth | app key `pracaisync`, hosted sign-in | register |
| PracHub | activity outbox; app grid | template |

## Agent folders (CLI defaults)
| Agent | Skills | Memory context | Vault directory |
|---|---|---|---|
| Claude Code | `~/.claude/skills/<skill>` | `~/.claude/pracaisync/memory.md` (add `@<path>` to CLAUDE.md by hand) | profile folder |
| Codex | `~/.codex/skills/<skill>` | `~/.codex/pracaisync/memory.md` | profile folder |
| PracAgent Lite | `%LOCALAPPDATA%\pracagentlite\skills\pracskills\<skill>` (or `PRACAGENTLITE_HOME`) | `…\memories\PRACSPHERE-CONTEXT.md` | profile folder |
Profile folder: `%LOCALAPPDATA%\pracaisync\<profile>` (Linux `~/.config/pracaisync/<profile>`), or `PRACAISYNC_HOME`.

## Remaining vault directory identity contract (2026-11-06)
Tenant header isolation is enforced, but the existing directory call still uses the `agent` service key with a node-configured `on_behalf_of` person. This slice does not establish a person-bound delegation/session contract or redesign that API. Resolve the identity authority with PracSIVault in a separate integration change; do not interpret tenant isolation as person authentication. Metadata-only VAULT_FIELDS filtering stays mandatory.
