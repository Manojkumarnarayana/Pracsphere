# Part 10 - Walk-in GST on suspense clears (B16)

PracBank workbench + PracBilling + GST. Follow the option approved in `03A-APPROVED-DATA-MODEL.md` (B16). This reverses FU1-03's "walk-in UPI credits clear by reclass to the retail sales ledger, GST not computed".

Option chosen in 03A, one of:
- **Consolidated B2C invoice**: clearing small credits to walk-in creates (or adds to) one B2C invoice per day or per month (setting) for the walk-in customer, GST split from the gross at the configured rate (setting; place of supply = the company's state), CGST/SGST lines, and the clear settles that invoice like a customer clear. Invoices are issued through the normal invoice path (numbering from Part 01, approvals as invoices).
- **Block**: refuse a walk-in clear unless a walk-in invoice for the amount/date exists, with a link to create one.

Either way:
1. Credits already cleared to walk-in by reclass before this part: list them (date, amount, journal) in a dry-run report; do not touch them unless the user approves a follow-up.
2. GSTR-1: the B2C (B2CS) summary includes these invoices by rate and place of supply (`modules/automate/gst/gstr1.py`).
3. Rounding: per invoice, to the paisa, tax + taxable = gross exactly.

## Tests
GST split rounding; per-day vs per-month grouping; second clear on the same day adds to the same invoice (or the approved behaviour); GSTR-1 B2CS totals; block path.

## NIVAH manual check
Read only: how many walk-in clears and how much would fall into each day/month, with the GST split at the configured rate.
