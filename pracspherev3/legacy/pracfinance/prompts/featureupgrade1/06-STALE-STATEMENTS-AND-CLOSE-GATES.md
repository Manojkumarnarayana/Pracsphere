# Part 06 - Stale statement alerts and close gates

1. Statement coverage per bank account = latest imported statement_end / transaction date. Derive it (query or view); only add a stored column if you show it is needed for performance, and then keep it maintained by `import_statement`.
2. Show it per account in `apps/bank` and on the Finance Home "Needs attention" card; warn when older than N days (entity setting, default 7).
3. PracClose checklist items (`close_checklist_items`), blocking period close when:
   - any active bank account's coverage does not reach the period end;
   - the suspense account balance at period end is not zero.
   Override allowed only with a reason by a user holding the close override permission; recorded in the audit trail.

Tests: coverage calculation, warning threshold, each gate blocks and each override is audited.
Manual script (NIVAH): accounts show coverage to 2026-09-07 and are flagged stale; closing Sep-2026 is blocked by both gates.
