# PAM-047 Ingestion channels: e-mail and cloud storage

Status: **Done, and unverified against every real provider** 2026-10-12 · Phase 2, after PAM-046 · Closes **GAP-PAM-30** for DEF-2 (cloud-storage and e-mail ingestion) · Adds GAP-PAM-55 (nothing here has touched a real mailbox or bucket) and GAP-PAM-56 (direct bank feeds, DEF-3, are still not built) · Requirements: PAM-ING-01 to PAM-ING-11 (new), PAM-INT-08 (amended) · New decisions: V1 to V17 in [PAM-000-DECISIONS](PAM-000-DECISIONS.md) · Migration: `127_pam_ingestion.sql`

**No real credential exists for this project. The mailbox, the bucket and the folder used by every test are stand-ins written for the tests, and no credential, bucket or key of another project was used.** What the tests prove is our code: the protocol handling of two clients, the rules about who may send and what is taken twice, the path into the normal upload path, and the screens. They do not prove how Gmail, Microsoft 365, Zoho, Amazon S3, MinIO, Cloudflare R2 or any real server behaves, and the tracker, the Settings and Integrations screens and every connection test say "Unverified" in those words.

## What was done

### Three channels, one registry (PAM-INT-01, PAM-INT-07, PAM-ING-01 to PAM-ING-03)
1. **Adapters in the connector registry of PAM-018**, with its encrypted write-only secret store, its status model, its redacted log and its test route. Two new connection kinds (`email`, `storage`; migration 127 replaces the CHECK of migration 015 and the Python enum) and three adapters: an IMAP mailbox (`integrations/ingestion/imap.py`), an S3-compatible bucket (`s3.py`) and a folder (`folder.py`). An adapter validates its plain settings (an unknown key is an error, a secret in plain settings is refused with the path of the key) and offers an optional hook that `connect` calls after a save, so `connect` still knows nothing about any particular system.
2. **E-mail over IMAP.** A poll lists the unread messages of a folder, describes each from its headers alone (sender, message id, size) and downloads only a message the policy accepts. Attachments are taken out of the message (an inline logo and an image under 8 KB are recorded as "not a document"), written to temporary paths inside the document store and handed to the **normal upload path** (`upload_documents`: validation by content, the malware scan under the policy in force, storage, duplicate detection, history, audit and the optional reading, and a `.zip` is unpacked as in PAM-045). Sign-in is a user name and a password; TLS (`ssl` or `starttls`) is verified; a clear-text sign-in is accepted only for a mailbox on the same machine.
3. **Cloud storage through an S3-compatible bucket.** `ListObjectsV2`, `GetObject`, `CopyObject` and `DeleteObject` over `httpx` with a hand-written AWS Signature V4 signer. After a file is taken it is moved to a processed prefix, deleted or left (`after_processing`). Path-style addressing for any other endpoint and for dotted bucket names; the processed prefix may not lie inside the read prefix.
4. **Cloud storage through a folder.** A scanner or a synced drive writes into a folder on the server; a poll (not an operating-system watcher) reads files that have stopped changing and moves them to `_processed`. The server owns the root (`PRACFINANCE_INGEST_FOLDER_ROOT`); a connection names only a relative sub-folder of its own company's folder.

### Taken once, and left alone when not welcome (PAM-ING-04, PAM-ING-05)
5. **Two tables** (`pam_ingest_runs`, `pam_ingest_items`). A message or file is concluded once per version, and a file (message id or key, name, SHA-256) is taken once; a concluded message that is still listed (its mark did not stick) is marked again without a second document; a failure does not block its retry, and after five failures the item is given up on. The database allows one running poll per connection.
6. **A sender allow-list per connection**: exact addresses and whole domains written `@vendor.com`, no wildcard, an empty list accepts nobody, the `From` header must name exactly one address. A refused message is recorded once and left unread. A connection may also require that a named receiving server wrote a passing DKIM, SPF or DMARC result aligned with the From domain.
7. **Marked processed only when something was taken.** A message with nothing usable, from an unwelcome sender, or that failed stays unread. Moving a message uses `UID EXPUNGE` after a copy (never a plain `EXPUNGE`) and needs UIDPLUS.

### What the server will touch (PAM-ING-06, PAM-ING-08)
8. **Hosts.** A bare name or address; the metadata names and link-local addresses never; private and loopback addresses only when the operator allows them; an optional allow-list; a name is resolved and every address checked just before connecting; certificates are always verified (the system roots plus an operator CA file, never a path from a connection); redirects are not followed.
9. **Folders.** `<root>/<legal entity id>/<sub-folder>`, proven to lie inside the company's own folder; no `..`, links, hidden folders or recursion; a changed file is not moved away unread.
10. **Secrets.** Read once when a poll opens its source, never logged or returned, and scrubbed from every remote error text (a server that repeats the password in its refusal is a test).

### Origin, actor and year (PAM-ING-07)
11. Each document's history and audit event carry `source`: channel, connection, message id or key, sender, subject and run. A manual poll runs as the person who pressed the button; a scheduled one as the person who created the connection while that person is active and may upload; another person can take the schedule over (audited). The financial year is the connection's or that of the arrival date.

### Scheduled polling (PAM-ING-10)
12. A job `automate.ingest.tick` per organisation on the existing job runner, queued when a connection that polls is saved and when a worker starts. Interval 60 s to 24 h; consecutive failures double the wait up to an hour; `PRACFINANCE_INGEST_ENABLED=false` stops scheduled polls only; a dead worker's run is closed after 15 minutes. No operating-system task or service is created.

### The screens (PAM-ING-11)
13. **Integrations** has a section "Documents from e-mail and cloud storage" and **Settings > Integrations** carries the same panel (the old "Not available" entries for cloud storage and e-mail are gone; only the bank APIs remain). Per channel: whether this server can run it and, if not, the server's own words; a typed form (a mailbox, a bucket or a folder, with "More settings"), checked beside the fields and again by the server, whose list of problems is shown; a write-only box for the password or the keys; **Test connection** with the list of what was checked; **Poll now**; the history of polls and of what happened to each message or file and why; switch on and off; "Run scheduled polls as me". Everything says "Unverified".

## A defect found on the way (fixed)
The first functional run showed every scheduled poll failing: the adapters are registered when the API imports the connect router, which a **job worker never does**. A poll now registers the built-in adapters itself (`TT-PAM-047-35` empties the registry and runs a tick).

## Changed outside the new code
`documents/upload.py` takes an optional `source` that goes into the history and audit event; `connect` gained the optional after-save hook; `ConnectorType` and the CHECK gained two values; `settings_center` lists the channels and stops listing the two as unavailable; the middleware maps the `/ingestion` routes (reads `automate.view`, a poll `automate.upload`, taking over the schedule `automate.settings.manage`); `workers/background_jobs.py` seeds the tickers; the functional runner gives the backend and worker a secret-store key, loopback hosts, a folder root and a short tick and starts the stand-in servers. Tests changed: `TT-PAM-036-16c`, `FT-PAM-036-03`, the settings and integrations vitest fixtures and `FT-PAM-018-01` (see V14 and V15); none weakened a behavioural assertion.

## Not built or not verified
- **Everything against a real provider** (GAP-PAM-55): IMAP servers differ in how they answer `FETCH`, `COPY` and `EXPUNGE`; S3-compatible services differ in addressing, regions, redirects, ETags and error bodies. The signer matches published vectors; the rest is untested against reality.
- Hosted mailboxes that require OAuth (Gmail, Microsoft 365) cannot be used with a password; no OAuth, POP3, IMAP IDLE, Graph/Gmail APIs, Google Drive, OneDrive, Dropbox or Azure Blob.
- A rebinding window between the address check and the connection; a message is held in memory (capped at 25 MB by default).
- No notification when a connection starts failing (the connection shows the reason and the history shows each run).
- Direct bank feeds (DEF-3, GAP-PAM-56).

## Evidence
See the tracker row and `apps/automate/tests/functional/PAM-047.md`. Live Tally and live AI cases are not part of this batch; the owner parked live Tally testing on 2026-10-12 and no `tally_live` case was run.
