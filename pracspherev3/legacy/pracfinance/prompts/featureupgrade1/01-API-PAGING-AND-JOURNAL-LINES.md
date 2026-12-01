# Part 01 - Bank transaction paging, journal-line lookup

Why first: the suspense workbench (Part 03) has to list 749+ lines, more than the current 500 cap.

1. `GET /bank/transactions`: add cursor pagination (opaque cursor over (transaction_date, id), `limit` up to 500, response includes `next_cursor`). Add filters: status (unmatched / matched / suspense ...), date range, amount range, direction (credit/debit), bank account. Keep the existing call shape working for current callers.
2. `apps/bank` feed: page through results ("Load more" or infinite scroll) and expose the new filters.
3. Add `GET /accounting/journal-lines/{id}` returning the line plus its journal header, mapped to the accounting read permission (no longer `__deny_unmapped_module__`).
4. The "Ledger line #..." link in the bank feed opens that journal (in PracLedger or a drawer).

Tests: paging is stable across inserts, filters combine, cross-entity ids return 404, permission mapping passes the gate.
Manual script: page through all NIVAH bank lines for Sep-2025..Sep-2026 and confirm the count equals 1,327; open the ledger line of a matched receipt.
