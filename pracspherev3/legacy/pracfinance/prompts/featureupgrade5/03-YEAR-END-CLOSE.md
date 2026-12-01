# Part 03 - Year-end close (request Phase 2: year-end) - closes GAP-ACC-06

Builds on Parts 01-02.

## 3.1 Retained earnings account (one commit)
- Per legal entity `retained_earnings_account_id` (equity account, same entity; validated). Store with the other per-entity accounting settings (same place as Part 02's `close_order_mode`). Endpoint to set (perm `setup.manage`), audited.
- Missing -> a **Setup gaps** item on Finance Home ("Choose the retained earnings account", blocking for year end) using the existing setup-gap mechanism (GAP-HOME-01 code). Do not guess NIVAH's account.

## 3.2 Closing entry (one commit)
- Service `prepare_year_end_close(entity, financial_year)`: allowed only when every period of the FY except the last is `hard_closed` and the last (Mar) is `soft_locked` with all modules soft-locked/closed and its checklist clear (except the year-end item itself).
- Journal `source_type='ledger.year_end_close'`, `source_id='<fy id>'` (unique -> idempotent: a second call returns the existing journal), dated the FY end date, posted with `allow_soft_locked=True` by a holder of `accounting.post_soft_locked` + new `period.year_end.close`: one line per income/expense account zeroing its FY balance (using `BALANCE_AFFECTING_STATUSES`), the net to the retained earnings account. Zero net profit still posts nothing but records "closed with no P&L" (decide and document).
- New checklist item `year_end_closing_entry` on the last period of a FY: blocked until the entry exists and P&L accounts net to zero for the FY.
- **Balance-sheet carry forward**: the ledger is continuous, so balance-sheet balances already carry into the new FY (the TB opening = balance before the range start, Part 05). No second entry is posted; state this in the doc and prove it with a test (opening of 1 Apr = closing of 31 Mar for every balance-sheet account; P&L accounts open at zero).
- FY lock: hard-closing the last period after the entry = FY locked. Add `financial_years.status` (`open|closed`) set when every period is hard_closed, or derive it - pick one, document.

## 3.3 Reopen (one commit)
- Reopening any period of a closed FY via the approved reopen flow reverses the closing entry (`reverse_entry`, reason = the reopen reason) and sets the FY back to open; closing again re-posts (new source id suffix or reversal-aware idempotency - document).
- Endpoints: `POST /api/v1/accounting/financial-years/{id}/year-end-close`, `GET .../year-end-close` (preview: lines it would post, net profit, retained earnings account, blockers). Permissions mapped in `authorization_enforcement.py`.

Tests: preview and post amounts on a fixture FY (income, expense, reversed journal ignored correctly), idempotent second call, blocked when an earlier period open / RE account missing / not soft-locked, carry-forward property, reopen reverses the entry and FY reopens, re-close.
