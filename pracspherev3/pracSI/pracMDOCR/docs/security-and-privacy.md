# Security and Privacy

PracMDOCR handles the most sensitive documents the practice holds: PAN cards, Aadhaar copies, DIR-3 KYC packs, bank
statements. It follows `pracSI/SUITE-CONTRACTS.md` sections 3-4 (data classes, DPDP Act 2023 rules). Built today:
PracAuth sign-in and grant checks, service-key hashing, audit + outbox (template). The rest is planned.

## Authentication and access
- PracAuth hosted sign-in only; grant `app:pracmdocr:<level>`. No local passwords.
- Service callers: `X-Prac-Service-Key` checked against hashed `SERVICE_KEYS`, scope `ocr`; a caller sees only jobs
  it submitted. PracHub webhooks: scope `events`.
- Level matrix: spec 06 section 1. Page images (unmasked by nature) need `member` (Q-12).

## Data classes
- Every job has a `data_class`; missing = `personal_sensitive`.
- Processing is local. The only outbound content is to pracAI: vault calls, and optional extraction with
  `require_local_model: true` for `personal_sensitive` (spec 05 section 9). If pracAI cannot confirm a local
  model, nothing is sent.

## DPDP Act 2023 rules applied
| Rule | How |
|---|---|
| Purpose limitation | `purpose` required on every job, from a fixed list; passed to pracAI on vault and reveal calls |
| Data principal link | `party_ids` (PracHub) on every job; data-principal request lists and purges by party (RET-04) |
| Minimisation | Aadhaar kept as last 4 only; identifiers as vault tokens; masked everywhere by default |
| Storage limitation | `retention_until` (default 90 days after close), daily purge, legal hold, "delete now" |
| Security safeguards | MultiFernet encryption at rest, TLS via Cloudflare, tenant isolation, audit trail |
| Accountability | audit rows for every change, reveal and unmasked export; pracAI keeps its own access log |
| No training | client data is never used to train models (pracAI rule) |

## Masking and reveal
- `mask()` keeps the last 4 characters (spec 05 s6.3). Used in UI, API responses, exports by default, logs, errors,
  outbox and webhooks.
- Reveal: `manager`, reason required, through pracAI `POST /api/vault/reveal` (purpose + job). The value is shown
  for 60 s, not stored in browser storage, and an audit row `field.reveal` is written here.
- Unmasked export: `manager`, reason, `export.unmasked` audit row.

## Encryption and keys
- Files, images, page text, Markdown and `value_plain` are encrypted with MultiFernet (`STORAGE_KEYS`, newest first).
- Keys live only in `backend/.env` / `.env.docker` (git-ignored). `docker.env.example` and `.env.example` hold
  placeholders only.

## Threats considered
| Threat | Control |
|---|---|
| SSRF through webhooks | targets only from the admin integrations table; jobs cannot set a callback URL |
| Malicious PDFs / decompression bombs | size and page caps, render pixel cap (e.g. 40 MP per page), pypdfium2 in the worker process with a per-page timeout |
| ReDoS from tenant rules | `regex` timeout 50 ms, 2,000-character match cap, save-time corpus test (spec 05 s8) |
| PII in logs | masking helper, JSON logs without values, leak-scan test |
| Cross-tenant access | `tenant_id` filter in the repository layer; tests |
| Leaked service key | hashed at rest, scoped, rotated by replacing the hash; fingerprints only in the UI |
| Password-protected PDFs | rejected; PDF passwords are never requested or stored |

## Licences
No AGPL libraries in the backend (PyMuPDF excluded). Engine licences: `ai-context/04-decisions-log.md`.
