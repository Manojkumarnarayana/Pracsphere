# Office client access and original business values

Implemented 6 November 2026 under CLT-01..12. This supersedes the old item-grant-only rule for party-linked client data; credential and employee-private data remain separate.

## Authority

Office Owner/Super Admin has all office clients. Super Admin means the actual verified `platform:admin` PracAuth role, never merely `app:pracsivault:admin`. Other office owners are configured as comma-separated `OFFICE_OWNER_BINDINGS=tenant-id|PracAuth-subject` pairs. Ownership cannot be claimed in a request body. Owners still need an active PracAuth session and vault app access. An owner binding in another tenant does not apply.

Employees get explicit persistent client assignments. Ordinary app administrators/managers cannot assign themselves clients. A person must sign in once before an owner assigns them. Existing item grants do not silently become assignments. Provision assignments before rollout; otherwise legacy party-linked access fails closed. Personal employee items are not readable by an office owner by rank. Credentials require both client assignment and their separate item-use/view grants; ownership does not automatically disclose portal passwords.

All item read/write/list/detail/document/history paths recheck current identity and assignment. Full-value client APIs introspect the current session and fetch current PracAuth roles on every call. PracAuth admin API configuration is therefore required; failure returns a fixed 503 and releases no original values. Credential executor rechecking retains its documented bounded five-minute/30-minute grace contract and rechecks current local assignments before use.

Client IDs are canonical PracHub UUIDs. New owner scope is confirmed against tenant-bound locally known links or the actual authenticated PracHub client master. The vault does not create a new client master. Assignment revocation blocks subsequent access, including old item grants, and cancels that person's open credential requests for the client.

## Person-bound API contract

Every endpoint below accepts the person's actual PracAuth Bearer, never a service key plus a `user`/`on_behalf_of` string. Responses are `Cache-Control: no-store` where they can contain identity or original client data. Full business values have effective `data_class=personal_sensitive` regardless of a stored caller-supplied lower label.

| Method / path | Request | Response / authority |
|---|---|---|
| GET `/api/client-access/me` | Bearer | `{user_id,tenant_id,is_owner,assigned_party_ids,data_class}`; fresh person |
| GET `/api/client-access/people` | Bearer | `[{user_id,name}]`; owner only, active people of same tenant |
| POST `/api/client-access/check` | `{party_ids:[uuid],purpose}` | `{party_ids,purpose,allowed:true,data_class}` or opaque denial; fresh person and all requested clients |
| GET `/api/client-access/{party_id}/assignments` | Bearer | `[{party_id,user_id,active}]`; owner only |
| PUT `/api/client-access/{party_id}/assignments` | `{user_id}` | Active assignment; owner only, existing tenant person and real Hub client |
| DELETE `/api/client-access/{party_id}/assignments/{user_id}` | Bearer | Inactive assignment; owner only, revokes open client credential runs |
| GET `/api/parties/{party_id}/records?purpose=accounting` | Bearer | `[{item_id,party_id,kind,fields,data_class,field_status}]`; exact permitted original business fields without a timed reveal dialog |
| POST `/api/client-access/resolve` | `{party_ids,purpose,tokens}` | `{items:[{token,party_id,type,value,data_class,field_status,restriction_code}],data_class}`; each token must belong to the requesting tenant and a requested assigned client; no unbound-token fallback |
| POST `/api/client-access/migrate-public` | `{apply:false,data_class:"personal_sensitive"}` | Counts only `{apply,inspected,affected,migrated}`; owner only. `apply:true` explicitly executes the controlled repair |

Scope and assignment requests reject extra fields rather than accepting caller-supplied identity claims. Supported office purposes include `accounting`, `tax_filing`, `kyc`, `gst_filing`, `roc_filing`, `drafting`, `legal_matter`, `support`, `onboarding`, `other` and the additional named domain purposes in `routers/client_records.py:PURPOSES`. Stored token collection purpose is provenance, not an implicit exclusive-use ACL: an assigned client's KYC PAN may be used for an authorised tax task. Unknown purposes fail before writes.

Business release uses the positive `client_data.CLIENT_FIELDS` list and only personal-info/identity-document items. Passwords, OTPs, PINs, API secrets, arbitrary secure notes and credential items are not ordinary client records. New unrecognised public fields are preserved encrypted rather than echoed as public. Public credential-key fields and unsafe login URLs are refused. Stored originals are not globally exposed by disabling a mask setting.

Regulated identifiers remain restricted. New typed Aadhaar intake keeps the existing last-four rule. Original-bearing legacy data is never silently truncated by storage repair, but generic release still withholds its complete original. `field_status` distinguishes `restricted_last_four_original_unavailable` from `restricted_original_not_disclosed`; neither claims a complete original. Person-bound token resolution returns `[REGULATED_AADHAAR_FIELD_RESTRICTED]` with `restriction_code:regulated_data_restricted`, allowing ordinary values in the same authorised batch to remain usable. No office-owner claim alone widens regulated disclosure.

## Legacy service contract changes

`/api/vault/tokens`, `/reveal`, `/masks` and `/tokens/release` now require both the scoped machine key and a genuine fresh person Bearer. Client-bound PII is checked against current assignments. `body.user` is not authority or the audit actor. `source_app` comes from the actual service caller; free-form `source_ref` is encrypted with the original value. Service-only clients must be updated to forward the requesting person's identity; no permissive fallback is enabled. The new person-only resolve API is preferred for local AI processing.

`AGENT_SERVICE_REQUESTS=false` also disables old machine-key credential directories/status/results that could name another person. The person-bound MCP bridge remains supported. The paired-browser `fill` exception remains its existing narrow audited contract, now additionally enforcing assignment and filtering legacy public metadata.

## Audit and diagnostics

Originals remain encrypted and are available only on authorised channels. Audit records and outbox payloads store structured verified actor/action/entity/client IDs, controlled enum/field names and counts. They do not store arbitrary reasons, notes, result text, display-name labels or unknown metadata strings. Input text that might be an unlabelled password is omitted rather than entrusted to regex detection. Known identifier/credential detection is additional defence. Invalid free-text identifiers are not accepted as opaque IDs. Forwarded IPs must be bare address literals, never zone strings. Validation errors contain fixed messages and safe field locations, without raw input.

Application Docker startup disables Uvicorn access logs. App-owned Nginx discards access/error URI logging, including rejected paths and queries. Operator-created command lines and upstream proxies must follow the same rule; this source change does not prove configuration of existing deployments. Identity is retained by verified subject ID rather than copying display names into audit strings.

## Controlled legacy repair

Existing rows may contain misplaced identifiers or secrets in plaintext `public` or old PII `source_ref`. Safe responses now filter those fields, but filtering is not encryption. An authenticated owner first calls migrate-public with `apply:false`; the response contains only counts. After reviewing backup/key recovery and counts, `apply:true` encrypts misplaced values in the existing item's ciphertext and clears their public copy in one transaction with audit. Conflicting originals are retained under encrypted legacy names, not overwritten. Employee-private items are excluded. Legacy source references move into token ciphertext. Errors roll back; no values appear in responses.

This implementation has not been run against existing client or production data. Back up keys and database and test restoration before applying. Free-form historical metadata outside those columns and external backups/logs require separate review; this repair is not a blanket claim that every historical metadata column is encrypted.

## Tests and deployment

`tests/test_client_access.py` covers exact PAN/DIN/bank release, owner/employee separation, app-admin self-grant denial, revocation, current-role/session failure, mixed token scopes, arbitrary diagnostic text, filtered legacy credentials, regulated-field status and preview/apply encrypted repair. Existing visibility characterization tests now assert the implemented desired behaviour. The PostgreSQL-only concurrent lease test is intentionally skipped on SQLite; only a real PostgreSQL run can prove its lock semantics. Root verification separately reports controlled PostgreSQL results.

Before rollout: apply Alembic revision `7f02a1c42026`, configure the real PracAuth admin API and authenticated owner bindings, provision assignments, review legacy repair counts, update service integrations and verify real sessions/approved local model routing. No production deployment or statutory portal action is implied by local tests.

## MCP reads and final release guards (9 November 2026)

[mcp-client-records.md](mcp-client-records.md) is the exact normal model-visible PS read-tool contract, including UUID/purpose-bound access checks, stable pagination, field-name-only discovery and complete selected values. The existing REST list response shape is unchanged. Postal aliases are expressly separate from authentication PINs; recognised bank/financial names are in the positive business policy. Unknown custom fields are withheld until classified.

Records and token resolution now refresh local person state and validate the genuine JWT/live introspection subject, tenant and session against the current canonical person/grant. After decryption, current record/token state is refreshed and compared, then current whole-client authority is checked immediately before success audit and return. Concurrent change/revocation withholds the result. Unsupported nested legacy value shapes return a fixed repair error rather than leaking a value-bearing validation exception; discovery and independent supported field batches remain available. No production repair ran.
