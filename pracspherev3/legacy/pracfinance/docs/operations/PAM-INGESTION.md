# Ingestion channels (PAM-047): e-mail, a bucket, a folder

What an operator and an administrator need to run them. **None of this has been used against a real mail or storage provider** (GAP-PAM-55); try it with a test mailbox and a test bucket before trusting it.

## Server settings (environment, `backend/.env`)
| Variable | Default | Meaning |
|---|---|---|
| `PRACFINANCE_SECRET_STORE_KEY` | none | Needed to keep a mailbox password or a bucket's keys (32 random bytes, URL-safe base64; `python -c "from app.integrations.secrets import generate_key; print(generate_key())"`). Without it the e-mail and bucket channels say they are unavailable |
| `PRACFINANCE_INGEST_FOLDER_ROOT` | empty | Folder channel only: a directory the server may read and write. A company's folder is `<root>/<company id>/<sub-folder>`. Empty: the folder channel is unavailable |
| `PRACFINANCE_INGEST_ALLOW_PRIVATE_HOSTS` | `false` | Let connections name private or loopback addresses (a mail server on the same network). Link-local addresses and the cloud metadata names are never allowed |
| `PRACFINANCE_INGEST_ALLOWED_HOSTS` | empty | Comma-separated host names a connection may name. Empty: any host that passes the checks above |
| `PRACFINANCE_INGEST_CA_FILE` | empty | A PEM file of extra certificate authorities for a mail or storage server with a private certificate. Certificates are always verified |
| `PRACFINANCE_INGEST_ENABLED` | `true` | `false` stops every scheduled poll on this server (manual polls still work) |
| `PRACFINANCE_INGEST_TICK_SECONDS` | `20` | How often the ticker looks for a connection that is due |

Scheduled polling needs a **job worker** (`python scripts/run_pam_worker.py` or `python -m app.workers.background_jobs`) running. Nothing here creates an operating-system task or service.

## Setting up a mailbox
1. Create a mailbox for the company and an **app password** (a password the mail provider lets IMAP use). Hosted providers that require OAuth cannot be used.
2. Integrations > Documents from e-mail and cloud storage > Add a connection > E-mail inbox: server, security (TLS), user name, the folder, and **the senders you trust** (addresses, or `@domain.com`). An empty list accepts nothing.
3. Open **Password**, type the password (it is stored encrypted and never shown again), press **Test connection**, then **Poll now**.
4. If messages should move out of the inbox, choose "move" and name a folder that already exists; the server must support UIDPLUS.
5. Tick "Also require the receiving server to vouch for the sender" only when your mail server writes an `Authentication-Results` header and you know its name.

## Setting up a bucket
Bucket name, the folder (key prefix), the service address for anything but Amazon S3 (https), region, then the **Access key id** and **Secret access key**. Use a key that can list, read, copy and delete only within the prefix. The test never writes to the bucket, so it cannot tell you the key may move files; a first poll does.

## Setting up a folder
Choose a sub-folder name; press **Test connection**, which creates the company's folder under the root. Point the scanner or the sync client at `<root>/<company id>/<sub-folder>`. Files are read once they have stopped changing for the settle time and are moved to `_processed`.

## When something does not work
- The panel names each channel and says why this server cannot run it. The connection card shows the last test's reason; **History** shows every poll and, for each message or file, what happened and why (not on the allow-list, not a document, rejected by the scanner, failed and will be tried again).
- A message that fails five times is given up on and shown as rejected; fix the cause and move the message back to the inbox as a new message, or upload the file by hand.
- Scheduled polls run as the person who set the connection up. If that person leaves or loses the right to upload, polls stop with that reason; another person presses "Run scheduled polls as me".
- Polling too often or with a wrong password: the wait doubles up to an hour after each failed run.
