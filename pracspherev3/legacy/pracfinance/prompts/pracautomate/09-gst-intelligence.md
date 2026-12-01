# PracAutoMate Part 09: GST Intelligence (PAM-026 → PAM-028)

Read `prompts/pracautomate/00-CONTEXT.md`, PAM-000-DECISIONS (D9, D10), APP-18 (the GST annex),
`APP-10-TAX.md`, `backend/app/modules/tax/` and the tracker.
**Precondition:** Part 06 is done. Requirements: pracautomatic.md §6 Module H, and Module I (GST rows).

**Extend `tax` for shared GST rule data. PracAutoMate orchestrates on top of it.**
Never auto-file returns or claim ITC. GST rules and rates are versioned data with effective dates.

## Batches
- **PAM-026 GST validation engine:** GSTIN format and checksum (shared with Part 05 if already
  built, so don't duplicate it), state-code ↔ place-of-supply ↔ CGST/SGST vs IGST classification,
  invoice tax arithmetic, HSN/SAC validation where reference data is loaded, and rate checks against
  versioned rate tables by invoice date. Registration master lookups only through an authorised
  source. If none is configured, mark them unavailable.
- **PAM-027 GSTR-2B reconciliation:** import the GSTR-2B JSON/Excel the user downloaded from the
  portal (no scraping; pracAuto may assist the download without bypassing OTP/CAPTCHA). Match against
  the purchase register (exact, fuzzy invoice-number normalisation, tolerance), classify the results as
  matched, mismatched, missing in 2B, or missing in books, run an ITC review with human decisions, and
  detect duplicate ITC. Add GSTR-1 data validation of outward vouchers.
- **PAM-028 GST exception reporting:** tax mismatch, supplier mismatch, missing invoice and
  duplicate ITC reports, with filters and export (CSV/XLSX), each drilling down to the voucher and document.

## Test scripts
**Unit**
- UT-PAM-026-01 the classification matrix: the same state → CGST+SGST; different states → IGST;
  SEZ/export → IGST (per configuration); an unregistered supplier → flagged.
- UT-PAM-026-02 rate lookup: an HSN/rate effective-dated table, with the rate on the day before,
  on, and after a change date. A rule-version change mid-period applies per invoice date.
- UT-PAM-026-03 tax arithmetic per line and per invoice, with rounding. HSN/SAC format and
  reference validation.
- UT-PAM-027-01 invoice-number normaliser (`INV/001/26-27`, `inv-1`, `INV 0001`). Supplier GSTIN
  + normalised number + date-window key.
- UT-PAM-027-02 the match classifier: matched / value mismatch / tax mismatch / missing in 2B /
  missing in books. Tolerance boundaries.
- UT-PAM-027-03 duplicate ITC key (the same GSTIN + invoice claimed twice across periods).

**Technical**
- TT-PAM-026-01 the GST rule and rate seed loads through a migration. A rule change is a new
  version row, never an update in place.
- TT-PAM-027-01 importing a synthetic GSTR-2B JSON (it follows the portal schema; build the
  fixture from the published structure, using synthetic GSTINs) → the rows are persisted. Malformed
  files are rejected with a reason.
- TT-PAM-027-02 a reconciliation run is persisted with every row's category. ITC decisions
  (accept/defer/reject) are append-only.
- TT-PAM-028-01 report endpoints and the CSV/XLSX export columns. Route-guard and tenant isolation.

**Functional**
- FT-PAM-026-01 an inter-state invoice booked with CGST+SGST → flagged in GST validation with an explanation.
- FT-PAM-027-01 import the synthetic 2B → a summary of matched/mismatch/missing counts → drill down
  from a mismatch to the voucher and document.
- FT-PAM-027-02 record ITC decisions (accept one, defer one, reject one with a reason) → reflected
  in the report and the history.
- FT-PAM-028-01 export the supplier mismatch report → the file opens with the expected columns.

Record in the tracker whether real 2B files were tested or only synthetic fixtures. Run all tiers
and the full regression.

Update the tracker, spec/11 and the narratives. Commit per batch. Finish with the standard report.
