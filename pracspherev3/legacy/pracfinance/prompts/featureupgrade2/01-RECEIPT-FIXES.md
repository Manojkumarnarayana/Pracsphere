# Part 01 - Receipt fixes (A4, A5, A6)

PracBilling only. Three commits. No dependency on Part 02.

## A4. Receipt numbering continues the existing series
Today `common.next_number` creates a `BillingSequence` on first use with prefix `RCPT` and value 1, and formats `{prefix}-{year}-{NNNN}`. NIVAH's receipts are `R2526-NNNN` (FY 2025-26) and `R2627-NNNN` (FY 2026-27), so the product would silently start a second series.
1. Make the receipt series configurable per FY in Billing Settings: prefix/format (a pattern such as `R{fy_short}-{n:04d}` giving `R2627-1012`, alongside the current `{prefix}-{year}-{n:04d}`) and next value. Keep the existing `billing_sequences` table if it can hold this (add a format column if needed - migration 150); do not add a parallel numbering table.
2. **Never start a new series silently.** When no sequence row exists for the receipt's FY and the company already has receipts in that FY (or any earlier FY), refuse with 409 `receipt_series_not_configured` and point to Billing Settings. The settings screen proposes the series by reading the highest existing number of that FY (e.g. "Found R2627-1011 as the highest; next will be R2627-1012").
3. Uniqueness: `receipts` has `UniqueConstraint(legal_entity_id, number)` in the ORM - verify the database constraint really exists (add it in the migration if not, after listing any duplicates on NIVAH read-only). `next_number` must skip a value that is already taken by a loaded receipt (the loader wrote numbers without advancing the sequence), never return a duplicate.
4. Setting a next value at or below an existing number of that series is refused (422).
5. Audit `billing.sequence.update`. Apply the same mechanism to invoices and credit notes only if it costs nothing extra; otherwise note it as a follow-up.

## A5. Deep link to /billing/#/receipts/new
Loading `/billing/#/receipts/new` directly hangs on "Loading receipt…" (`apps/billing/src/pages/invoicing/ReceiptForm.tsx` ~line 90 waits on `invoices.loading && !invoices.data`; `routes.tsx` maps `/receipts/new`). Find why the invoice list query never settles without the list page having run first (entity context not ready, query disabled, missing default params), fix the root cause so the form initialises on its own, and add a vitest (or a Playwright check in the npx-cache pattern used before) that loads the route cold. Also check `?customer_id=` / `?invoice_id=` prefill on a cold load.

## A6. Reference / UTR only where it exists
Required for `bank_transfer`, `neft`, `rtgs`, `imps`, `upi`, `cheque`; optional for `cash`, `card`, `other`. Today `billing/schemas.py` requires it for everything except cash in two places (~line 803 receipt create, ~line 1130 received-now). Put the rule in one function (e.g. `receipt_logic.reference_required(mode)`) used by both schemas, the Tally-receipt accept path and the suspense director receipt, and mirror it in the receipt form and the "Received now" card (label shows "required" / "optional" by mode). Card stays optional by request; document that.

## Tests
A4: unit tests for the format pattern and the "skip taken numbers" walk; technical: refusal with no series when prior receipts exist, continuing R2627 after 1011, refusing a next value <= highest, concurrent allocation gives two different numbers. A6: a mode x required matrix test.

## NIVAH manual check
Read only: highest R2526 / R2627 numbers and any duplicate numbers. Then (only when the user says so): Billing Settings -> configure FY 2026-27 receipts; record a receipt; it gets the next R2627 number. Cold-load `/billing/#/receipts/new`. Record a cash receipt with no reference.
