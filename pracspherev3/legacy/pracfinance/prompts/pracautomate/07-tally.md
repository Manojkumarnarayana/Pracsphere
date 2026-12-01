# PracAutoMate Part 07: Tally Prime Integration (PAM-018 → PAM-022)

Read `prompts/pracautomate/00-CONTEXT.md` (especially **Live Tally rules**), PAM-000-DECISIONS
(D5, D10, D12), APP-18 (the Tally annex), `APP-16-CONNECT.md`, `D:\pracspherev3\PracSync\README.MD` and
`PROJECT_CONTEXT.md`, `PracSync/backend/app/tally/` (client, xml_builder, xml_parser, parsers),
and the tracker.
**Precondition:** Part 06 is done. Requirements: pracautomatic.md §6 Module F.

**Reuse PracSync's Tally XML/HTTP knowledge per D5. Do not write a second independent Tally client.**
PracSync's stored Tally data is the **local database** (never call it a cache).

**Live environment:** TallyPrime at `http://localhost:9000`, company **`Test`** (GUID
`93e4896b-491d-40b6-979e-fd73abce32f6`, books from 2026-04-01). It is the only company you may write
to. Use the `PAMTEST-<runid>-` prefix for everything you create, and clean up in teardown.
The company was empty on 2026-10-10, so the live tests must create the masters they need.

## Batches
- **PAM-018 Integration architecture:** the connector registry in `integrations/` plus management in
  the `connect` module/app (D10): connection records per company, an encrypted credential store
  (secrets never returned by read APIs), a status model, and connection logs. Generic adapter interface
  for Tally and future systems.
- **PAM-019 Tally connectivity layer:** implement D5. Company discovery, connectivity diagnostics
  (host/port reachable, target company loaded, Tally version/release), timeouts, and an explicit
  `SVCURRENTCOMPANY` on every request. If a deployed backend can't reach a LAN Tally, the UI must say
  so and offer the agent path. Never fake a connection.
- **PAM-020 Masters sync:** import groups, ledgers, stock items, cost centres and voucher types.
  Map Tally ledgers ↔ PracFinance accounts, with a mapping review UI. Optionally push missing
  PracFinance ledgers to Tally (create only, after confirmation).
- **PAM-021 Voucher sync:** export posted vouchers (sales, purchase, receipt, payment, journal,
  credit/debit note) as Tally XML. Store the Tally GUID/remote ID per voucher, plus an idempotency
  key, so a voucher is never posted twice. Keep a sync execution log per voucher, with the request
  and response stored redacted.
- **PAM-022 Sync error recovery and reconciliation:** failed-sync retry with backoff, conflict
  handling (voucher changed or deleted in Tally after export), and a books-vs-Tally comparison
  report (counts and amounts by voucher type and date, then voucher-level differences).

## Test scripts
**Unit** (no network; use the fixtures from Part 01 in `backend/tests/pam/fixtures/tally/` and PracSync's samples)
- UT-PAM-019-01 parse `company_list.xml` → company `Test`, the GUID, books from 2026-04-01.
- UT-PAM-019-02 parse Tally import responses: `CREATED`/`ALTERED`/`ERRORS`/`EXCEPTIONS` counts,
  `LINEERROR` messages, and `LASTVCHID`.
- UT-PAM-020-01 parse the group and ledger collections, including parent group and GUID.
  Ledger-mapping suggestion (exact name → alias → fuzzy).
- UT-PAM-021-01 voucher XML builder **golden files**, one per voucher type: date `YYYYMMDD`, the
  `ISDEEMEDPOSITIVE` and amount-sign convention (Dr negative, Cr positive in ledger entries), GST
  ledger lines, narration and voucher number.
- UT-PAM-021-02 XML escaping: ledger names with `&`, `<`, apostrophes and unicode round-trip correctly.
- UT-PAM-021-03 idempotency key: the same voucher gives the same key; any line change gives a new key.
- UT-PAM-022-01 retry backoff schedule and max attempts. Conflict classifier (amount changed,
  deleted, ledger renamed).

**Technical (mocked Tally, always run)**
- TT-PAM-019-01 connection refused / timeout / non-XML response → a diagnostic status with a
  readable reason, and no exception escapes.
- TT-PAM-018-01 credential redaction: connection read APIs and the sync logs never contain secrets.
- TT-PAM-021-01 export via a mocked HTTP server → a sync log row with the GUID. Re-export → no second create.
- TT-PAM-022-01 a mocked Tally error on the first attempt and success on the retry → one voucher
  and a two-attempt log.
- TT-PAM-018-02 route-guard and tenant isolation for the connection and sync endpoints. Company B
  cannot trigger a sync of company A.

**Technical (LIVE: marker `tally_live`, run with `PAM_TALLY_LIVE=1 PAM_TALLY_URL=http://localhost:9000 PAM_TALLY_COMPANY=Test`)**
- TT-PAM-019-L1 discovery lists `Test` with the recorded GUID, and diagnostics report "connected, company loaded".
- TT-PAM-020-L1 create the ledgers `PAMTEST-<runid>-Supplier` (Sundry Creditors),
  `PAMTEST-<runid>-Purchases` (Purchase Accounts), and `PAMTEST-<runid>-Input CGST` and
  `-Input SGST` (Duties & Taxes). Re-import the masters → all four are present with GUIDs and mapped.
- TT-PAM-021-L1 export an intra-state purchase voucher dated in April 2026 (10,000 + 900 + 900 =
  11,800) → the response shows `CREATED=1`. Fetch it back by voucher number → the ledgers and
  amounts match exactly.
- TT-PAM-021-L2 re-export the same voucher → the voucher count for the run prefix is unchanged
  (idempotent).
- TT-PAM-021-L3 export one voucher of each other type (sales, receipt, payment, journal, credit
  note, debit note), using the run's ledgers → all created and fetched back.
- TT-PAM-022-L1 export a voucher that references a non-existent ledger → the Tally error is
  captured and the sync status is `failed`. Create the ledger, retry → created exactly once.
- TT-PAM-022-L2 the books-vs-Tally comparison for the run's vouchers → zero differences.
- Teardown: delete only `PAMTEST-<runid>-*` vouchers, then ledgers. Verify that no prefixed
  objects remain. If Tally is unreachable or `Test` isn't loaded, **skip with the reason**. Never
  fall back to mocks while reporting a live pass.

**Functional**
- FT-PAM-019-01 the Integrations screen shows Tally connected, company `Test`, and the version.
- FT-PAM-020-01 Import masters → the mapping screen lists Test's ledgers. Map one to a PracFinance
  account and save; it persists after a reload.
- FT-PAM-021-01 post a voucher in PracFinance → Sync → the status is Synced with the Tally voucher
  number. **Manual check for the user:** the voucher appears in TallyPrime › Day Book of company
  `Test` with the same amounts. Record the result in the FT case.
- FT-PAM-022-01 stop the Tally server (or point to the wrong port) → diagnostics show "not
  reachable" and the sync goes to the retry queue. Restore it → the retry succeeds once.
- FT-PAM-022-02 the comparison report shows the run's vouchers as matched.

Record the live run (date, run ID, pass/skip counts) in the tracker and spec/11. Only call Tally
"verified" if the live suite passed. Update the narratives, commit per batch, and finish with the
standard report.
