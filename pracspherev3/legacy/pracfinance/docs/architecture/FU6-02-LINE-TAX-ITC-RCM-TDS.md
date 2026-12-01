# FU6-02 - Per-line GST, ITC category, reverse charge and TDS on supplier bills

Feature Upgrade 6, Part 02 (prompts/featureupgrade6/02-LINE-TAX-ITC-RCM-TDS.md). Built 2026-10-22 on branch `fu6-assets-payables` (worktree `D:\pracspherev3-fu6`). Migration 166.

## Why
A bill had one header switch `itc_eligible` for all its GST, no way to self-assess reverse-charge GST, and no TDS: the supplier was owed the full total and TDS had to be booked by hand outside PracPayables.

## What was built
| Item | What | Where |
| --- | --- | --- |
| 2.1 | Migration 166: lines `itc_category` (CHECK eligible / ineligible_17_5 / capital_goods; backfilled from the header `itc_eligible`), `itc_block_reason`, `rcm`, `tds_section`, `tds_rule_key`, `tds_rate`, `tds_amount`, `tds_reason`; bills `tds_mode` (none / bill / line), `tds_section`, `tds_rule_key`, `tds_rate`, `tds_base`, `tds_amount`, `tds_reason`, `rcm_tax_total`. Schemas accept / return them; an explicit 17(5) line needs its clause; TDS fields must match the mode | `migrations/166_fu6_bill_line_tax.sql`, `payables/models.py`, `schemas.py` |
| 2.2 | Pure `payables/tax.py`: `compute_line_tax`, `compute_tds`, `rule_rate`, `find_tds_rule`, `tds_base`, `pick_role_account`. `create_bill` computes per-line treatment, header totals (what the supplier charges), RCM total, TDS (from PracAutoMate's rule set in force), `balance_due = total - TDS`, and refuses (422) a missing TDS / RCM payable role. `post_bill`: input credit per category (charged and RCM separately), Cr AP total - TDS, Cr GST RCM payable per component, Cr TDS payable per section. Debit notes reverse only what the supplier charged. `bill_balance` used by payments, debit notes and the PracBank suspense unwind | `payables/tax.py`, `payables/service.py`, `bank/suspense_service.py` |
| 2.3 | `GET /api/v1/payables/tax-options` (payables.view): TDS rules in force + notice, 17(5) clauses, role accounts. Line grid: GST %, ITC category with the 17(5) clause picker, RCM tick, line-mode TDS section; TDS panel (mode, section, rate, amount, reason); totals Taxable / GST (input) / RCM (self-assessed) / Bill total / TDS / Payable to supplier. Client mirror `apps/payables/src/app/tax.ts` | `payables/tax_options.py`, `api/payables.py`, `apps/payables/src/**` |

### Posting (one journal, `payables.bill`, key `payables-bill:{id}`)
| Line | Debit | Credit |
| --- | --- | --- |
| eligible | line account: taxable; input GST accounts: GST | AP: taxable + GST |
| capital_goods | as eligible (flag kept for GSTR-3B / asset reporting). If depreciation is claimed on the tax component, the credit is not allowed (s.16(3) CGST Act) | as eligible |
| ineligible_17_5 | line account: taxable + GST | AP: taxable + GST |
| RCM, eligible | line account: taxable; input GST: GST ("RCM input ...") | AP: taxable; GST RCM payable: GST |
| RCM, ineligible | line account: taxable + GST | AP: taxable; GST RCM payable: GST |
| TDS (bill or line) | - | TDS payable: TDS (AP reduced by the same) |

Worked example (technical test TT-FU6-02-20): rent 1,000 @18% eligible, canteen 200 @18% blocked (17(5)(b)(i)), legal fees 500 @18% RCM, TDS 194C 2% on 1,200 -> Dr rent 1,000, canteen 236, legal 500, CGST 90+45, SGST 90+45; Cr AP 1,892, RCM CGST 45, RCM SGST 45, TDS 24 (2,006 each side). Bill total 1,916, balance due 1,892.

## Decisions (delegated, small)
1. **`tds_rule_key` stored beside `tds_section`** (not in the prompt): 194J has two rules (professional / technical) with different rates, so a section alone is ambiguous. A section with one rule is accepted alone; an ambiguous section is 422 naming the keys.
2. **Rule set**: the organisation's PracAutoMate TDS rule set in force (`tds.rules.in_force`), reviewed or not, as PracAutoMate itself does; the form shows the "No reviewed rule set" notice. No second rate table.
3. **Rate**: by the supplier PAN's holder type via PracAutoMate's `check_pan` (PAN, else the PAN inside the GSTIN): individual/HUF rate, else the other rate; no valid PAN -> the rule's no-PAN rate when higher (s.206AA), as PracAutoMate's `assess`. Thresholds, specified-person rates and certificates are not applied (GAP-PAY-09); a person overrides rate or amount with a reason (>= 3 characters). An override equal to the rule is not an override.
4. **Base**: taxable value excluding GST (CBDT Circular 23/2017); a rule marked `incl_gst` adds the charged GST. Bill mode excludes RCM lines (the prompt's "lines that are not RCM-only" read as "not RCM lines"); line mode uses each line with a section, RCM or not. Round-off is never in the base. Rounding as the rule says (`rupee` / `down` / `none`).
5. **Role account choice**: the only active role account, else the only one whose code or name contains the hint (the section, e.g. "TDS Payable 194J"; the component, e.g. "CGST RCM Payable"); none or ambiguous -> 422 saying what to set up. Checked on create and again on post (a role removed in between gives the same 422; nothing posts).
6. **Header totals stay "what the supplier charges"**: `tax_total`, `cgst_total`... exclude RCM GST (kept in `rcm_tax_total`), so `total = subtotal + tax_total + round_off` still holds and every existing reader (PracTax register, PAM GST register, close checks) sees the invoice as printed. A line's `tax_amount` is its GST (self-assessed on an RCM line); `line_total` is what the supplier charges for it.
7. **Input credit is aggregated per line** (each line's CGST/SGST/IGST, an unsplit amount to the recoverable account). For a header-only bill this is the old result; a bill mixing split and unsplit lines now sends the split parts to their component accounts.
8. **Schema: input account still required for any charged GST** (as before, whatever the category); an RCM line needs one only when its credit is claimed.
9. **Debit note on a TDS bill (the rule chosen)**: the note reduces what is owed to the supplier and reverses cost and input credit on charged GST in proportion; the TDS and the RCM liability are not changed; the note is capped at `balance_due` (which excludes TDS). Correcting a TDS already deducted is a person's act (GAP-PAY-11).
10. **26Q register**: PracAutoMate's `pam_tds_entries` needs a PAM voucher (`voucher_id NOT NULL` FK) and `tds/apply.py` only applies to vouchers, so the existing service cannot take a payables source; per the prompt this is a gap (GAP-PAY-08), not a direct table write.
11. **17(5) clause** is stored as text: a PracAutoMate ITC rule key from the picker, or `other_17_5`. Required only when the line itself says `ineligible_17_5` (a header-only `itc_eligible=false` bill is accepted as before, with no clause).
12. **`bank/suspense_service.refresh_bill_status`** recomputes `balance_due` when a suspense-cleared supplier payment is reversed; it now subtracts `tds_amount`, else a TDS bill would show the TDS as owed to the supplier after an unwind. One line, same rule as `payables.service.bill_balance`.
13. **Line-mode overrides** are accepted by the API (per-line `tds_rate` / `tds_amount` / `tds_reason`) but the form offers overrides only in bill mode; line mode shows the rule amounts.

## At the FU5 merge
- Nothing new: the journal keeps `source_type="payables.bill"`; `tds_payable` and `gst_rcm_payable` role accounts are liabilities credited only by module journals - FU5 may flag them `is_control` (Part 05) if manual journals should not touch them.

## Tests
- Unit (no DB): `tests/test_fu6_02_line_tax_schema.py` (8), `tests/test_fu6_02_line_tax.py` (22 incl. parametrised); FU6-01 unit and `test_payables.py` unchanged.
- Technical (throwaway DB): `tests/pam/technical/test_fu6_02_bill_tax.py` (6: the mixed bill's GL, payment of total - TDS, debit note on a TDS bill, line mode with two TDS accounts, 422s incl. role removed before post, header-only payload), `test_fu6_02_tax_options.py` (1).
- Regression: `test_pam052_bridges.py`, `test_pam016_posting.py`, `test_pam048_settlement.py`, FU6-01 technical tests.
- Frontend: vitest `apps/payables/src/app/tax.test.ts` (9) + `lines.test.ts` (9); mocked Playwright `apps/payables/tests/screens.mock.cjs` mode `02` (8 checks) and the FU6-01 mode (11 checks).
- There is no linter in the repository (not added).

## Manual check
1. Settings: give a liability account the TDS payable role and another the GST RCM payable role.
2. New bill for a supplier with a company PAN: rent 1,000 @18% Eligible; canteen 200 @18% Ineligible-17(5) with "Food, beverages..."; legal fees 500 @18% RCM; TDS on the bill 194C. Totals: Taxable 1,700, GST 216, RCM 90, Bill total 1,916, TDS 24, Payable 1,892.
3. Submit, approve (another user), post; the journal matches the example above. Pay 1,892: the bill is paid.

Screenshot: `docs/architecture/fu6-screens/02-bill-tax-1440.png`.
