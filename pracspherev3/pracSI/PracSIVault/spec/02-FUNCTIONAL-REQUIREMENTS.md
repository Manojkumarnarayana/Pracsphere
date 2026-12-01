# 02 Functional requirements

Status: **B** built in v0.1, **PL** planned.

## Items (ITM)
- ITM-01 B A member+ creates an item: kind, title, link (party/office/user), portal, visible fields, secret fields.
- ITM-02 B A `party` item MUST be an authorised assigned/owned client (CLT) and reference a party that PracHub knows; a snapshot (name, type, identifier) is kept.
- ITM-03 B Secret fields are encrypted; lists and details show masks only (passwords fully hidden, PAN `AB•••••34F`, others last 4).
- ITM-04 B Changing a secret creates a new version, records `secret_changed_at` and clears `rotation_due`.
- ITM-05 B Archive / restore; archiving cancels open PracAgent requests.
- ITM-06 B Optional `expires_on` (passport, DSC, subscription); the summary lists the nearest expiries.
- ITM-07 PL Expiry reminders as PracHub activity / PracWorkOS tasks 30 and 7 days before.
- ITM-08 PL Import from CSV / browser password export into personal items, then share.

## Access and sharing (ACC)
- ACC-01 B Permissions per item: `view`, `use`, `edit`, `share`. `view` implies `use`.
- ACC-02 B Grants go to a person or to a level-and-above, optionally until a date; revoked grants are kept for history.
- ACC-03 B Creation never assigns a client. Only after CLT client authorisation, a firm credential creator gets all four item permissions; client business data uses CLT rights. The owner of a personal item has all and no one else sees it.
- ACC-04 B App admins may manage sharing of already-authorised firm credential items but see secrets only via a grant, including one they give themselves (audited).
- ACC-05 B A person who cannot see an item gets 404, not 403, so its existence is not confirmed.
- ACC-06 PL Groups/teams as principals (PracWorkOS teams) once PracAuth exposes them.

## Reveal (REV)
- REV-01 B Credential reveal remains controlled by view and reason. Assigned/owned client business values use CLT full-record access without a timed credential-style dialog. Legacy reveal rechecks current identity and filters credential fields out of client-data items.
- REV-02 B Reveals are audited with verified actor/action/client IDs, controlled field names and version; arbitrary reason text is omitted from both audit and outbox, never the value.
- REV-03 PL Re-authentication (PracAuth step-up / Prac2FA) before reveal of `credential` items.

## PracAgent (AGT)
- AGT-01 B PracAgent lists the items it may use for a person (filters: party, portal): metadata and masks only.
- AGT-02 B It requests one action on one item for one person, with purpose and task reference.
- AGT-03 B Allowed only if: item active; item `agent_access=use`; the person is active and has `use`; the action is in the item's `agent_actions` (empty = any); the party matches.
- AGT-04 B If allowed and no approval is needed, a single-use lease is issued (default 10 minutes). Only its hash is stored.
- AGT-05 B The lease is redeemed only by an executor (scope `redeem`), once; the person's active status and current app level are checked through the existing PracAuth bounded recheck before decryption, then local item/use permissions, allowed action and matching client are checked again. A currently approval-required action needs a recorded decision by a different person. Request, item and person must have the same tenant. Confirmed person revocation closes the lease and audits refusal; PracAuth unavailable beyond the configured grace returns 503 without consuming it. Recheck/grace intervals remain the suite defaults (5/30 minutes); this does not promise instantaneous detection of a PracAuth-only change. Explicit local revocation remains immediate.
- AGT-06 B PracAgent reports the result (ok, summary, output references such as SRN or a PracVault document id).
- AGT-07 B The person or an approver can stop an open request.
- AGT-08 PL Executor reports each step (login done, file downloaded) so the item history shows the run checklist.

## Executor fill for a person (EXE) - built 2026-11-05 (D-09)
The pracBrowser desktop's "Fill sign-in from vault" button: the person at a paired desktop, on a portal login page with
a client selected, has their own credential typed into the user ID and password boxes (never the sign-in click; captcha
and OTP stay human). A person's use, not PracAgent's: no agent request, no lease, `agent_access` and
AGENT_SERVICE_REQUESTS are not involved.
- EXE-01 B `GET /api/executor/items?on_behalf_of=&party_id=&portal=&host=` (scope `fill`): active `credential` items the
  person may fill, metadata and masks only. With `party_id`, other clients' items are left out (firm and personal items
  without a party stay); with `host` (the tab's host), only items EXE-03 would accept for that page.
- EXE-02 B `POST /api/executor/fill {item_id, on_behalf_of, executor, portal_host, party_id?, purpose}` ->
  `{item_id, portal, public, secret}` once, `Cache-Control: no-store`; `secret` holds only `username`, `user_id`,
  `password`.
- EXE-03 B Checks, in order: ALLOW_HUMAN_REVEAL on (403 `human_fill_off`); same firm (`X-Prac-Tenant`, 403
  `wrong_tenant`); the person known here, active, and still ACTIVE with the grant in PracAuth (422 `unknown_person`,
  403 `person_revoked`, 503 `pracauth_unavailable`); item visible to the person (404); active (409 `archived`); kind
  `credential` (422 `not_a_credential`); the person holds `FILL_PERMISSION` (default `use`, or `view`; 403
  `no_use`/`no_view`); an item linked to a client is used only for that client (422 `party_mismatch`); the page host is
  a sign-in host of the item's portal (`app/portal_hosts.py`) or the host of its `public.login_url`, exact match
  (422 `credential_portal_mismatch`).
- EXE-04 B Audit `item.fill` (actor = the person; executor, calling service, host, portal, party, purpose, field names,
  version) and `item.fill_refused` (code) for permission, client and host refusals; never a value.
- EXE-05 B At most `FILL_PER_MINUTE` (20) fills per person per minute (429 `rate_limited`).
- EXE-06 B Scope `fill` is issued to pracBrowser only (`deploy-pracsi.ps1`: `redeem|vault|fill`). It names the person
  in `on_behalf_of` next to a machine key, which pracSI rule 9 otherwise forbids: allowed here because pracBrowser
  authenticated the person with their paired device token (re-checked against PracAuth) and this vault re-checks the
  person against PracAuth itself (D-09).

## Approvals (APR)
- APR-01 B Actions in `APPROVAL_ACTIONS` plus the item's `approval_actions` wait for approval.
- APR-02 B Approver: someone other than the person PracAgent works for (maker-checker) who has `share` on the item, or is manager+ with any permission on it.
- APR-03 B After approval the lease is handed to PracAgent once, on its next poll.
- APR-04 PL Approval notification (PracHub activity + e-mail from mail@db2.in).
- Approval never replaces the human steps: captcha, OTP, DSC, final submit and payment are done by a person.

## Audit (AUD)
- AUD-01 B Every state change and every access (reveal, document open, agent request, approval, use, refusal, result) writes an audit row and an outbox event to PracHub, in the same transaction.
- AUD-02 B Audit rows contain field names, never values. Tested.
- AUD-03 B Item history view for anyone with a permission on the item.
- AUD-04 PL Tamper evidence: hash chain over audit rows.

## Revocation (OFF)
- OFF-01 B Removing a grant takes effect on the next request and cancels that person's open agent requests on the item.
- OFF-02 B Offboarding (manager+): local user suspended; all their grants revoked; agent requests for them cancelled; every credential/API key they could view or did reveal flagged `rotation_due` with the reason.
- OFF-03 B Restore sign-in does not restore grants.
- OFF-04 PL Personal items of a leaver: transfer or purge decision (Q-03).

## PII tokens (PII)
- PII-01 B `POST /api/vault/tokens`, `/api/vault/reveal`, `/api/vault/tokens/release`, scope `vault`: the contract pracMDOCR's `HttpVault` already uses (taken over from the old pracAI vault). PII-02 B `POST /api/vault/masks {tokens}` → `{items: [{token, type, masked}]}`, scope `vault`: masks only, never values; unknown, other-tenant and released tokens left out (for pracAI, 2026-11-03).
- PII-02 B Aadhaar is kept as the last 4 digits only.
- PII-03 PL Link a token to a party item so staff see it in the client record.

## Documents (DOC)
- DOC-01 B PDF/JPEG/PNG (magic bytes checked), up to `MAX_DOCUMENT_MB`, encrypted with the item key.
- DOC-02 B Opening needs `view` and a reason; audited.

## Screens (UI)
- UI-01 B Vault list with filters and stat cards; client view `/parties/{party_id}` (other apps link here).
- UI-02 B Item page: details with reveal, document, change secret, Sharing, PracAgent settings, History.
- UI-03 B Approvals; Agent activity; People (remove access / restore).
- UI-04 PL Embedded "Vault" tab in PracHub's party page.

## Authorised client data (CLT) — implemented 2026-11-06
- CLT-01 B Owner/Super Admin has all office clients; employees only explicit persistent tenant-scoped assignments. `platform:admin` is verified live; app admin is not owner. Tenant|subject owner bindings are deployment controlled.
- CLT-02 B Only a fresh authenticated owner administers assignments. Client creation or item grants never self-assign. Revocation gates old grants, lists/detail/search/history/documents/credential execution and cancels open client runs.
- CLT-03 B Full business records return exact permitted PAN/GST/CIN/DIN/bank values from encrypted storage without per-use reveal dialogs, always personal_sensitive and no-store. Credentials/PIN/OTP/private employee records are excluded.
- CLT-04 B Token resolution uses the person's genuine fresh Bearer, current assignment and each token's actual non-null tenant/client scope. Mixed unauthorised batches release nothing. Recognised professional purpose reuse is allowed; collection purpose is provenance.
- CLT-05 B Legacy PII APIs require service scope AND a genuine fresh person Bearer; body user/source_app cannot confer authority. Token source_ref is encrypted, no arbitrary unknown purpose accepted.
- CLT-06 B Full raw reads/client mutations fail closed on session/person revocation, app-grant loss, tenant mismatch or identity-service failure. Credential executor bounded recheck remains documented separately.
- CLT-07 B New sensitive public business fields move to encrypted storage; unsafe public credentials are refused. Legacy responses filter public data; owner preview/apply maintenance encrypts misplaced public originals and source refs without output or overwriting conflicts. No automatic production repair.
- CLT-08 B Audit/outbox use positive structured IDs/enums/counts; arbitrary reasons/labels/unknown strings, credential/token/cookie metadata and malformed identifiers are omitted. IPs are bare literals; validation errors do not echo input. Private URI access logging is disabled in app-owned containers.
- CLT-09 B Owner/me/people/read/resolve/assignment/repair response schemas and routes are documented in docs/client-access.md. No external app imports or shared databases.
- CLT-10 B Aadhaar remains last-four on new intake and generic disclosure. Legacy original-bearing values are preserved encrypted during repair but not released. field_status accurately distinguishes unavailable from restricted originals; no universal legal basis is inferred from office role.
- CLT-11 B Test real PostgreSQL concurrent lease redemption separately; SQLite is not evidence of row-lock semantics.
- CLT-12 B Full client UI uses owner-authority metadata, subject/client/session-separated short-lived query state, no-store and current-auth checks; see UI acceptance tests. Its evidence is recorded by the frontend subphase.
- CLT-13 B Person-authenticated MCP `client_access`, `check_client_scope` and `client_records` expose typed personal-sensitive read contracts. Full permitted originals remain intact; existing credential tools stay bridge-only. Scope input is UUID-bound and whole-client batches fail closed.
- CLT-14 B Client records page by stable UUID without decrypting discarded pages; field-name-only discovery and positive field selection support large records without masking or truncating values. Exact postal aliases and recognised bank/financial fields remain usable, while authentication PINs and unknown custom fields remain excluded. Selected malformed legacy value shapes fail safely; valid independent batches remain available.
- CLT-15 B Record/token release revalidates current stored state after decryption, then current genuine subject/tenant/session, canonical and local active person, grant and assignments before success audit/return. Mid-read revocation, local offboarding, client movement/archive/value change and token release withhold output. This is not a distributed atomic identity transaction.
- CLT-16 B Clearly labelled credential and Aadhaar/UID fragments in business prose/supported JSON keys or extraction descriptors are protected with explicit status; exact ordinary PAN/bank/postal/policy/financial content and encrypted originals remain intact. Mixed person-bound resolution batches use a self-describing restricted marker for regulated tokens rather than blocking ordinary business values. Unknown clients/tokens still fail closed. This is bounded format protection, not universal DLP.
