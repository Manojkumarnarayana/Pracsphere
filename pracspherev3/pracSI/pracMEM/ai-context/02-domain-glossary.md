# 02 - Domain glossary

| Term | Meaning |
|---|---|
| Space | A container for memory: `dev_repo`, `dev_app`, `party`, `matter` or `firm`. Sets class floor, retention, members, review mode. |
| Side A / side B | Developer memory (coding agents) / practice memory (apps and staff). Same pipeline, different spaces. |
| Session | One agent session or one app-defined unit of work; holds events. |
| Event | A raw captured item (prompt, tool use, app event, note). Short-lived. |
| Event inbox | Encrypted holding table for raw text until pracAI redaction succeeds. |
| Observation | A compressed, typed memory item (`decision`, `change`, `fix`, `feature`, `discovery`, `fact`, `preference`, `status`, `note`) with provenance. |
| Summary | Per-session record: request, done, learned, open items, next steps. |
| Context block | Wrapped text given to an agent at session start. |
| Context pack | Wrapped text given to an app for a party, matter or space. |
| Review queue | Checklist of observations to confirm, failed batches and stuck redactions. |
| Spool | Local file where the CLI keeps events it could not send. |
| `<private>` | Tag a user types around text that must never be captured. |
| Vault token | `pii:<uuid>` reference to a value in pracAI's vault; shown as a mask. |
| Developer token | Per-user, per-machine credential the CLI uses; revocable. |
