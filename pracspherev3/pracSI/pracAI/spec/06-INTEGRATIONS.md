# 06 - Integrations

All integrations are HTTP. pracAI does not import other apps' code or read their databases. Calls into pracAI use
`X-Prac-Service-Key` (scopes in spec 04) and `X-Prac-Tenant`. All PL unless stated.

## 1. Callers
| Caller | Call | Data class | Notes |
|---|---|---|---|
| pracMDOCR | `POST /api/extract` | usually `personal_sensitive` (KYC, DIN forms) | local model only; identifiers stored in the vault when `store_in_vault`; returns tokens + masks. pracMDOCR keeps tokens, not values. |
| pracMDOCR | `POST /api/tasks/classify_document/run` | caller's class | when its rules cannot decide the document type |
| pracAgentChromeEX backend | `POST /api/tasks/map_ocr_to_mca_form/run`; `POST /api/vault/reveal` (`vault_reveal.pan`, `.din`, ...) | `personal_sensitive` | reveal happens just before filling a portal field in the user's session; `job_ref` = the fill run id |
| pracBrowser | `POST /api/vault/tokens` for identifiers read from portals | `personal_sensitive` | never passwords (VLT-09) |
| PracROC | `draft_from_facts` (board resolution, notice), `summarise_document`, Knowledge ask | `client_confidential` | results go to PracDraftDesk or PracROC; final documents to PracVault |
| PracDraftDesk | `draft_from_facts` (letter variants) | `client_confidential` | the draft text is pasted into a template field; PracDraftDesk's sanitiser applies |
| PracFinance, PracGST, PracTax, PracWorkOS, PracSupport | `summarise_document`, `answer_with_context`, `classify_document` | caller's class | the change is recorded in each app's own `spec/06-INTEGRATIONS.md` by that app's session (pracSI AGENT.md) |

Each caller sends `purpose` and `party_ids`. A caller that cannot supply a `data_class` gets `personal_sensitive`
handling (local only), which is safe but slow.

## 2. PracAuth (built, from template)
Hosted sign-in, JWKS verification, grant `app:pracai:<level>`, JIT users, 503 when PracAuth is down. `pracai` must be
registered as an app key in PracAuth and in each app's `governance.py` copy (done here; PracAuth registration is a
manual step, Q-09).

## 3. PracHub (built client, from template)
- Activity events: outbox -> `POST /api/events/ingest` with `HUB_SERVICE_KEY` (`events:write`). Events: `provider.*`,
  `model.*`, `policy.updated`, `task.published`, `vault.revealed`, `vault.deleted`, `vault.rotated`, `consent.*`,
  `retention.purged`, `usage.daily_summary`, `budget.warning`.
- Party webhooks: `POST /api/events/party` (scope `events`), `party.merged` re-points `party_ids` (INT-02).
- Party names for redaction: pracAI MAY fetch party display names from PracHub (`parties:read`) to add them to
  `known_entities` when a caller sends only `party_ids` (RED-02).

## 4. Model servers (infrastructure)
| Server | Licence | API used | Notes |
|---|---|---|---|
| llama.cpp `llama-server` | MIT | `/v1/chat/completions`, `/v1/embeddings`, `/health`, `json_schema` / `grammar` for constrained output | default; Docker profile `llm` (image `ghcr.io/ggml-org/llama.cpp:server`), CPU, one model per process; a second process with `--embedding` serves the embedding model (Q-10 port) |
| Ollama | MIT | OpenAI-compatible `/v1/*` and `/api/embed` | alternative for running several models with on-demand loading; `format` JSON schema support |

Both are driven over HTTP from Python (suite rule 1). pracAI never downloads model weights itself; an admin places
GGUF files in `models/` (or `ollama pull`), and records the licence in the model record.

## 5. External providers (optional, per tenant)
| Provider | API | Conditions before enabling |
|---|---|---|
| Anthropic (Claude) | Messages API, `https://api.anthropic.com/v1/messages` | tenant admin records DPA and no-training terms (commercial terms say API data is not used for training by default; the admin confirms the current terms); key stored in the vault |
| OpenAI | Chat Completions / Responses API | same; API data not used for training by default under current business terms; admin confirms |

The flags `has_dpa` and `no_training_agreement` are set by a tenant admin with an evidence note (document reference)
and are audited. pracAI does not verify contracts; it enforces the flags.

## 6. PracVault
Final documents (approved resolutions, letters) are filed by the calling app, not by pracAI. pracAI keeps no files:
knowledge documents are text only. If a knowledge source needs the original file, the document record stores the
caller's `source_ref` (e.g. a PracVault document id).
