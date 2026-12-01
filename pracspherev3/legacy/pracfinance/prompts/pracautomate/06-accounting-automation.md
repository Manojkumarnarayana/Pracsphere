# PracAutoMate Part 06: Smart Bookkeeping and Voucher Engine (PAM-012 → PAM-017)

Read `prompts/pracautomate/00-CONTEXT.md`, PAM-000-DECISIONS (D4), APP-18, `spec/04-ACCOUNTING-ENGINE.md`,
`APP-02-LEDGER.md` and the tracker.
**Precondition:** Part 05 is done. Requirements: pracautomatic.md §6 Modules D and E, and §8.

**This is the most correctness-critical part. Ledger stays the system of record.**

## Batches
- **PAM-012 Accounting classification engine:** classify an extracted document into a voucher type
  (sales, purchase, receipt, payment, journal, contra, credit note, debit note). Rules first,
  historical matching second, the LLM only as a suggestion with evidence.
- **PAM-013 Ledger mapping:** match vendors and customers to existing Ledger accounts/parties,
  expense categorisation, tax-ledger mapping (input/output CGST/SGST/IGST/cess by D9 rule data),
  cost-centre assignment via `accounting/dimensions`, and company default mappings. Every suggestion
  carries its evidence (rule hit, past voucher, similarity score).
- **PAM-014 Voucher preparation:** voucher drafts and lines (multi-line Dr/Cr, GST components, cost
  centres, narration, attachments), and the full state machine from APP-18 with guarded transitions.
  Include a duplicate-voucher check.
- **PAM-015 Accounting validation:** Decimal-only money, balanced Dr = Cr, the rounding policy,
  open-period and period-lock checks, FY/company enforcement, account-active checks, and tax-line
  consistency. **Any** voucher (AI or manual) must pass it before `Validated`.
- **PAM-016 Approval-controlled posting:** posting through the D4 contract into Ledger, transactional,
  with an idempotency key per voucher (a retry never double-posts). Approval comes from
  `platform/approvals` with configurable policy (amount and confidence thresholds force review). Keep
  a posting audit trail. Posted vouchers are immutable; corrections go through reversal entries.
- **PAM-017 Exception handling:** an exceptions queue (validation failures, posting failures, mapping
  gaps), retry and resolve flows with reasons, and links back to the document and fields.

## Test scripts
**Unit**
- UT-PAM-012-01 the classification rule table: each document type and direction → the expected
  voucher type (all 8 types).
- UT-PAM-013-01 ledger-match scoring ranks an exact GSTIN match over a name match over history.
  Ties are deterministic.
- UT-PAM-013-02 tax-ledger mapping: intra-state → Input CGST + Input SGST; inter-state → Input
  IGST; the sales side maps to output ledgers; cess maps separately.
- UT-PAM-014-01 the voucher builder for each of the 8 voucher types produces balanced lines.
  Golden example: intra-state purchase, taxable 10,000 @ 18% → Dr Purchases 10,000 · Dr Input CGST
  900 · Dr Input SGST 900 · Cr Supplier 11,800.
- UT-PAM-014-02 **exhaustive state machine:** every (from, to) pair is either allowed or rejected
  as specified. Posted → anything except Reversed is rejected.
- UT-PAM-015-01 money is Decimal only: a float input raises an error. The rounding policy
  (half-up to 0.01, round-off line) is tested on known awkward amounts.
- UT-PAM-015-02 property test (hypothesis, if allowed by D12, otherwise a 1,000-case seeded random
  loop): any generated voucher that passes validation has Σ Dr = Σ Cr.
- UT-PAM-016-01 approval policy: amount ≥ threshold, or confidence < threshold → review required.
- UT-PAM-016-02 the reversal builder mirrors every line, with the same amounts and swapped sides.

**Technical** (DB-backed: the first real posting tests in PracFinance, so document the fixture pattern)
- TT-PAM-016-01 post an approved voucher → the Ledger journal exists with identical lines and links back.
- TT-PAM-016-02 **idempotency:** two concurrent posts of the same voucher (`asyncio.gather`) →
  exactly one journal.
- TT-PAM-016-03 a failure injected mid-post (the ledger raises) → full rollback; the voucher stays
  `Posting Pending` or `Failed` with no partial journal.
- TT-PAM-015-01 a period lock or closed FY → posting is rejected with a typed error.
- TT-PAM-016-04 editing a posted voucher → 409. Reversal → an opposite journal is posted and both are linked.
- TT-PAM-014-01 duplicate voucher (same supplier, invoice no., FY) → blocked with a reference to the original.
- TT-PAM-016-05 tenant isolation on voucher read, approve and post. The approval permission is enforced.
- TT-PAM-017-01 posting failure → an exceptions queue item with a cause. Resolve and retry → posted once.

**Functional**
- FT-PAM-014-01 an intra-state purchase invoice (18%) → the proposal matches the golden lines →
  approve → post → the journal is visible in the **Ledger app**.
- FT-PAM-014-02 an inter-state invoice → a single IGST 1,800 line.
- FT-PAM-016-01 a voucher above the amount threshold cannot be posted without approval; the button
  is disabled with the reason shown.
- FT-PAM-016-02 reject with a reason → the state is Rejected and the reason is visible in the history.
- FT-PAM-016-03 reverse a posted voucher → a reversal journal appears in Ledger, and the original is unchanged.
- FT-PAM-017-01 an invoice from an unknown supplier → "unmapped ledger" exception → map it →
  resolved → posted.

Run all tiers and the full regression. Update the tracker, spec/11 and the narratives. Commit per batch.
Finish with the standard report.
