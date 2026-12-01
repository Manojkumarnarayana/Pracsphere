# 07 Non-functional
- Lease TTL 600 s (setting). Reveal display 30 s in the UI.
- Document limit 10 MB (setting); PDF/JPEG/PNG only.
- List endpoints filter in Python after a grant-based SQL pre-filter; fine to a few thousand items per firm. Revisit
  with SQL-side permission filtering beyond 10k items.
- Backups: database dump via PracDevOps; `VAULT_KEYS` backed up separately and offline. A restore test (decrypt one
  item from a dump with the backed-up key) belongs in the monthly PracDevOps checklist.
- All timestamps UTC; UI shows local time.
