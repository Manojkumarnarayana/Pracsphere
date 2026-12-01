# 08 - Acceptance criteria (backend/tests)

- `test_sync.py`: node create/rotate/revoke and key auth; effective channels; scanner rules (nested skills, name
  clashes, hidden/cache/oversize skipped, unchanged rescan); plan filtered by groups and blob access limited to the
  plan; run checklist in any order, attention, retry -> `redo`, mark done; proposals (diff, unsafe path, no change,
  read-only accept, writable accept, stale base); relay sealed (no plaintext in DB or audit), idempotent, forwarded,
  ciphertext dropped, back-off; purpose and keys required; context with ceiling; vault fields stripped, masks only at
  personal_sensitive, gated by ceiling, events mark/purge, vault 403 -> 410 + purge; worker pass.
- `test_cli_e2e.py`: real CLI against a live API: init, note, sync of all four channels into a temporary agent home;
  local edit kept, reported and proposed; library change and removal applied; offboarding deletes the directory;
  a failed channel does not block the others (exit 2, run `attention`); bad key refused.
