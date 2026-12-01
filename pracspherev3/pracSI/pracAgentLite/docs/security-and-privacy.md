# Security and privacy

- **Who the agent is.** Always the person signed in to its pracMCP connection (`pmcp_`). The connection ends when
  PracAuth disables the person or removes the grant (suite rule 9). No shared keys naming a person.
- **Secrets.** Provider API keys and `PRACMCP_KEY` live in the profile `.env` only; never in `config.yaml`, skills or
  transcripts.
- **Portal logins.** From PracSIVault only. The model sees ids, portal, client and masks. The single-use pass stays
  in process memory (at most 9 minutes), goes straight to pracBrowser and is consumed there. Nothing is logged.
  Every use is audited in PracSIVault; sensitive actions need a colleague's approval.
- **Personal data.** `pracsphere-pii` masks PAN, Aadhaar, GSTIN, bank account and card numbers in tool results
  (last characters kept). Masking is not a data-class change: `personal_sensitive` work must use a local model or
  pracAI (Q-04). Since gap1 P0-06 the example config defaults to the local model server run for pracAI (`127.0.0.1:8363`).
- **Human steps.** CAPTCHA, OTP, DSC signing and final Submit/Pay stay with a person; no captcha solving or evasion.
- **Network.** `security.allow_private_urls: false`; gateway API server off; no Docker compose run (Q-06).
- **Local data.** Sessions and memory are on the person's machine in `%LOCALAPPDATA%\pracagentlite`; unmasked raw
  files the agent reads are not encrypted by it (Q-07).
- **Upstream security scope.** `SECURITY.md` (upstream) for core issues.

## Model route (gap1 P0-09, 2026-11-04)
- Default (`cli-config.yaml.example`): provider `custom`, `base_url: http://127.0.0.1:8363/v1`, model
  `qwen2.5-7b-instruct-q4_k_m` = pracAI's approved local model server (pracAI `docs/setup.md`). Client work and every
  `personal_sensitive` / `client_confidential` data class stays on this route; the vision auxiliary follows the main
  provider (seen in the smoke run log).
- External providers (OpenRouter, Anthropic, Gemini, ...) only per invocation (`--provider`/`--model`) for public or
  internal work, and only when their API key is present in the agent's env; keep those keys out of the agent's env on
  machines that handle client data.
- The agent talks to the model server directly: pracAI's own redaction, consent and usage audit do not apply to these
  calls (open, spec/09 Q-04). The `pracsphere-pii` plugin masks identity numbers in tool results.
