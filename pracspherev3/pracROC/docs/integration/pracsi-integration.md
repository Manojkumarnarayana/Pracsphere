# pracSI integration in PracROC (fill-data + results webhook)

Status: built 2026-10-31, tested locally (pytest + a scripted cross-app check against pracAgentChromeEX with its fake
dev services and a throwaway Postgres). Not deployed, not accepted. Shared rules: `../../../pracSI/SUITE-CONTRACTS.md`
(data classes s3, PII vault s4, cross-app calls s6). Consumers: pracAgentChromeEX (spec 06 s3, Q-03/Q-20), pracBrowser
(spec 06 s4), pracMDOCR (webhook only).

## 1. Fill-data (read-only)

Auth: PR-065 integration service client (`POST /api/v1/integration/oauth/token`, client credentials, scope
`integration.read`; contract `pracsphere-integration-contract-v1.md`). The tenant comes from the token only;
`X-Prac-Tenant` sent by callers is ignored here. Every read writes one `security_audit_events` row
(`INTEGRATION_FILL_DATA_READ`, paths and counts only, never values).

| Method | Path | Notes |
|---|---|---|
| GET | `/api/v1/integration/entities/search?q=&kind=company\|director` | `{items: [{kind, id, party_id, name, identifier}]}`; q matches name, CIN/LLPIN, DIN or the exact id; never PAN |
| GET | `/api/v1/integration/filings/{filing_id}/fill-data?form_code=&director_id=` | form defaults to the filing's; another `form_code` -> 409 `form_code_mismatch`; `director_id` must be appointed in the filing's company (else 404) |
| GET | `/api/v1/integration/entities/{entity_id}/fill-data?form_code=` | company / LLP |
| GET | `/api/v1/integration/directors/{person_id}/fill-data?form_code=&entity_id=` | director / KMP person; `entity_id` adds that company and the appointment |

Not found or another tenant's record: 404. Missing/invalid token: 401. Token without `integration.read`: 403.

Response:

```json
{"subject": {"kind": "company", "id": "uuid", "party_id": "uuid|null", "name": "...", "identifier": "CIN U...", "filing_id": "uuid"},
 "form_code": "INC-22", "form_version": "2026.1", "definition_source": "instance|tenant|repository|none",
 "data_class": "client_confidential|personal_sensitive",
 "fields": {"entities.cin": "U72900TG2020PTC123456",
            "company_office_history.postal_code": "500081",
            "director_kmp_people.pan": {"token": "pii:<uuid>", "mask": "XXXXXX001Z", "kind": "pan"},
            "director_kmp_people.email": {"withheld": "vault_unavailable", "kind": "email"}},
 "form_fields": [{"field_key": "company.cin", "label": "...", "section": "Company", "required": true, "binding_path": "entities.cin", "resolved": true}],
 "unresolved": [{"binding_path": "director_kmp_people.din", "reason": "director_not_selected"}],
 "attachments": [{"attachment_code": "PROOF_OF_OFFICE", "name": "...", "required": true, "present": false, "file_name": null, "document_reference": null, "status": null}],
 "generated_at": "2026-10-31T10:00:00Z"}
```

- **Keys are PracROC binding paths** (`<table>.<column>`), the vocabulary of `form-definitions/*/*/definition.json`.
  Consumers map them to their own paths (pracAgentChromeEX: `catalogue.ROC_BINDINGS` -> `roc.*`).
- **Which paths:** the bound fields of the form definition plus the subject's standard set
  (`backend/app/services/fill_data/bindings.py` `STANDARD`: entity, current registered office, director, appointment,
  filing). Paths PracROC cannot resolve are listed in `unresolved` (`unknown_binding`, `director_not_selected`, ...).
- **Definition version:** the filing's form instance version, else the tenant's current imported version, else the
  repository's current `definition.json`. Released versions are never changed. `director_kmp_people.full_name` is read
  as the `name` column (alias for the 2026.1 DIR-3 / DIR-12 / INC-9 definitions; known gap 2).
- **Attachments:** the definition's attachment rules; `present` comes from the form instance's uploads when the filing
  has a form instance. No file content is returned.

### Personal data (Q-03: PracROC tokenises)

PAN (company and director), director date of birth, phone, e-mail and passport number are never sent in clear. PracROC
calls pracAI `POST {PRACAI_URL}/api/vault/tokens` (`X-Prac-Service-Key: PRACAI_SERVICE_KEY`, scope `vault_write`;
`X-Prac-Tenant` = the PracAuth firm, `PRACAUTH_TENANT_ID` else `PRACAUTH_TENANT`) with purpose `roc_filing`, the
entity's `party_id` and `source_ref` `pracroc:<filing|entity|director>:<id>`. pracAI kinds used: `pan`,
`date_of_birth`, `phone`, `email`, `passport`. pracAI returns the same token for the same firm + kind + value; PracROC
also caches tokens in-process for an hour, keyed by a SHA-256 of (firm, kind, value).

Withheld reasons (the field is `{"withheld": reason, "kind": kind}`, never the value):
`vault_unavailable` (PRACAI_URL / PRACAI_SERVICE_KEY unset, pracAI unreachable or refusing), `invalid_identifier`
(pracAI rejected that one value; other fields are still tokenised), `tenant_not_mapped` (the PracROC tenant is not
the one mapped to the PracAuth firm, so there is no firm to tokenise under).

Not tokenised: DIN, names, addresses (pracAgentChromeEX's catalogue treats them as non-PII). Aadhaar is not held in
the director master and is never sent.

## 2. Results webhook `POST /api/events/pracsi`

Auth: `X-Prac-Service-Key` that PracROC issued to the sender, scope `events` (`SERVICE_KEYS`,
`python -m app.platform.service_keys new pracagent events`). The caller name must be `pracagent`, `pracbrowser` or
`pracmdocr` (else 403 `sender_not_allowed`; PracHub's `events` key cannot post here). `X-Prac-Tenant` (or the body's
`tenant_id`, as pracMDOCR sends it) must be the mapped PracAuth firm (403 `tenant_mismatch`; 409 `tenant_not_mapped`
when no firm is configured). Missing `event_id` -> 422.

Answer: `202 {"event_id", "accepted": true, "duplicate": false, "outcome", "filing_reference_id"}`; a repeat of the
same `(sender, event_id)` answers `200` with `duplicate: true` and the first outcome, and changes nothing.

| Sender / event | What PracROC does | Outcome |
|---|---|---|
| pracagent `run.completed`, run status `completed` / `completed_with_manual_steps`, `source_ref.filing_id` | `results.srn`, `challan_no`, `ack_no`, `amount_paid` onto a `filing_references` row of that filing: the row with `portal_reference = pracagent:run:<run id>`, else the one with that SRN, else the only empty reference, else a new one (`PRIMARY`, or `RESUBMISSION` when the filing already has references). Amount paid sets `payment_status = PAID` | `reference_created`, `reference_updated`, `evidence_conflict` |
| pracbrowser `job.done`, `job_type = mca.srn_status`, `job.source_ref = "filing:<uuid>"` | the reference holding `result.srn` (or a new one): `approval_status` / reference `filing_status` from the portal text (approved/registered -> `APPROVED`, rejected -> `REJECTED`, resubmission -> `RESUBMISSION_REQUIRED`, else `PENDING`), `response_code` = portal text | as above |
| pracbrowser `job.done`, `job_type = mca.company_master`, `job.source_ref = "entity:<uuid>"` (PR-033) | stored as an `mca_snapshots` row and the entity's MCA sync-state snapshot for the company-master comparison; the master is never changed (a person accepts field by field) | `snapshot_recorded` |
| pracbrowser any `job.*` for a lookup PracROC requested (`mca_sync_jobs.external_reference = pracbrowser:job:<id>`) | the lookup's status moves (WAITING_FOR_HUMAN / COMPLETED / FAILED / CANCELLED); closed lookups never move again | (as the other rows) |
| pracbrowser other job types | recorded only | `recorded` |
| pracmdocr `ocr.job.*` | recorded only | `recorded` |
| any other type / no filing ref / filing of another tenant | recorded only | `recorded`, `no_filing_ref`, `filing_not_found` |

Rules:
- **Evidence is write-once.** An SRN / challan / acknowledgement already on the reference is never replaced; the event
  is stored as `evidence_conflict` with the field names in `detail` and the history row's notes.
- The filing record gets the evidence mirrored only where it has none (`mirror_evidence_to_filing`).
- **HARD RULE 3:** the receiver never changes the filing's own `filing_status`, a checklist item, a work task or a
  workflow step. It records evidence; people decide what is done.
- Every write: `filing_reference_history` (`PRACSI_*`), `security_audit_events`
  (`FILING_REFERENCE_RECORDED_BY_SERVICE`), `platform_audit_events` (`pracsi.event_received`) and the outbox via
  `emit_record_changed(filing, "updated")`, in the same transaction.
- Stored events: `pracsi_inbound_events` (migration `0078_pracsi_inbound_events`), unique `(sender, event_id)`;
  `payload_json` has PAN/Aadhaar-shaped strings redacted and is capped at 64 KB.

## 3. Settings

| Setting | Meaning |
|---|---|
| `PRACAI_URL`, `PRACAI_SERVICE_KEY`, `PRACAI_TIMEOUT_SECONDS` (5) | pracAI vault for tokenising; unset = PII withheld |
| `SERVICE_KEYS` | add `pracagent:<sha256>:events`, `pracbrowser:<sha256>:events`, `pracmdocr:<sha256>:events` |
| `PRACAUTH_TENANT_ID` / `PRACAUTH_TENANT`, `PRACAUTH_DEFAULT_ORG` | the firm <-> tenant mapping (platform-contracts.md) |

Integration service client for pracAgentChromeEX: create one per PracROC tenant (integration clients admin API,
scope `integration.read`) and give the id/secret to PracAgent as `PRACROC_CLIENT_ID` / `PRACROC_CLIENT_SECRET`.

## 4. Gaps

- nginx (`infrastructure/nginx/pracroc.conf`) proxies only `/api/v1`, `/api/manifest` and `/api/health`: neither
  `/api/events/pracsi` nor the older `/api/events/party` reaches the API through the web container. Senders must call
  the API directly until a location is added (deployment change, not made).
- "Fill on portal" action on a filing (PracAgent `POST /api/service/run-requests`, scope `runs`) is not built.
- Event-filing workspace documents are not yet listed as attachments; only form-instance uploads count as `present`.
- pracAI kinds vs PracAgent's reveal scopes: PracROC tokenises with pracAI's real kinds (`date_of_birth`, `phone`);
  PracAgent's pracAI key must hold `vault_reveal.date_of_birth` / `vault_reveal.phone` (its Q-19 asked for `dob` /
  `mobile`). Seen in the cross-app check: PAN reveal works, DOB reveal is refused until the scopes match.
- One service client is bound to one PracROC tenant; PracAgent holds one `PRACROC_CLIENT_ID`, so one PracAgent
  deployment serves one PracROC tenant (the mapped firm) today.
- No UI lists `pracsi_inbound_events` (staff see the effect on filing references, MCA lookups and the
  company-master comparison). PracROC requests lookups itself since PR-033 (`app/integrations/mca/pracbrowser.py`,
  settings `PRACBROWSER_URL`, `PRACBROWSER_SERVICE_KEY`, `PRACBROWSER_SESSION_ID`, `PRACBROWSER_TIMEOUT_SECONDS`).

## pracAI for AI answers (gap1 P0-06, 2026-11-04)

Compliance Review answers come from pracAI `POST /api/tasks/answer_with_context/run` (scope `tasks`, `X-Prac-Tenant`, data class
`client_confidential`, purpose `roc_filing`); see `docs/security/ai-model-calls.md`. Settings: `PRACAI_URL`, `PRACAI_SERVICE_KEY`
(the same key as the vault-token call, now also scope `tasks`), `PRACAI_AI_TIMEOUT_SECONDS` (default 150).
