# Part 07 - Tally customers and the Tally receipts flow (B9, B10)

PracBilling. Two commits. Follow `03A-APPROVED-DATA-MODEL.md` (B9, B10). Builds on FU1-08 (Tally receipt proposals).

## B9. Tally customer sync
1. From the local Tally masters, every Sundry Debtors ledger with no PracBilling customer (name, code, trade name, or an existing Tally-ledger alias; case/spacing ignored) becomes a proposal: **Create customer** (prefilled from the Tally ledger: name, GSTIN, state, address, credit period if Tally has it) or **Link to existing** customer.
2. Either decision stores the Tally ledger name as an alias of that customer (per 03A: `source='import'`, `source_ref='tally_ledger'`, or the approved alias type), so the FU1-08 receipt scan and Part 06 resolve it next time.
3. Dismiss with reason; rescan refreshes open proposals. Audit `billing.tally_customer.create|link|dismiss`. `billing.manage`.
4. NIVAH: GANTALAGARINIKH must appear. FU1-08's `customer_not_found` issue on a receipt proposal links to this screen.

## B10. Tally receipts flow
1. **Scheduled scan**: add the FU1-08 receipt scan as a step after `vouchers` in the Tally schedule (`automate/tally/schedule.py`). It only creates/refreshes **proposals** - no receipt or journal - so it does not break FU1-08's rule that no background job creates billing documents; record that this reverses the "person-triggered" decision (confirmed in 03A). The screen shows the last scan time; "never scanned" disappears.
2. **Accept where the bank line is in suspense**: when the voucher's bank line exists and is suspense-backed, Accept creates a Part-03 (FU1) suspense **clear to customer** for that line (`clear_id` is already a proposal column) instead of a new receipt; never both. If the line already has a live receipt or clear, Accept links to it and creates nothing.
3. **Interest credits**: bulk-dismiss selected proposals whose party is an interest ledger, and, where the bank line is unbooked or in suspense, route it to the interest income account (entity setting) via the reclass path. Reason required, maker-checker as reclass.

## Tests
B9: proposal per unmatched ledger, create, link, alias written, rescan, dismiss. B10: scheduled step creates proposals only; accept-into-clear; no duplicate receipt; bulk interest routing with approval; idempotency.

## NIVAH manual check
Read only first: proposals for Tally vouchers 5, 15 and 3 (GANTALAGARINIKH Rs 70,000, Rs 2,50,000; S V R Prasad Rs 2,00,000) and the interest vouchers. Then only when the user says so.
