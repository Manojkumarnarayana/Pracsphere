# Journey J2: GST reconciliation (books vs GSTR-2B / GSTR-1 / GSTR-3B)

Written 2026-11-04 by gap1 P2-12 **before** the run. The fresher uses only what the screens say. Results and the score are
added in the "Run result" section after the run.

**Story.** UAT client `UAT-GAP1-P2-12 GST Client` (regular taxpayer, monthly GSTR-1 and GSTR-3B, synthetic GSTIN) has engaged
the firm for a monthly GST reconciliation of May 2025. The fresher imports the purchase register and the GSTR-2B, runs the
reconciliation, follows up mismatches, checks books against GSTR-1 and GSTR-3B, gets a reviewer's sign-off, asks the client to
confirm the mismatch list through the client portal, and the firm bills.

## Expert checklist

Statutory references are to the CGST Act 2017 and CGST Rules 2017 as the expert reads them on 2026-11-04; **unverified**
until a professional signs off.

| # | Requirement | Source | Phase |
|---|---|---|---|
| G1 | Engagement for the client with the GST reconciliation service and fee agreed | Firm control; contract 10 | Engagement |
| G2 | Preparer and a different reviewer named; the preparer is assigned to the client (per-client access) | Hard rule 3; PracGST per-client access (P0-07) | Engagement |
| G3 | A job exists for the engagement and the PracGST work is linked to it (no re-entry of the client) | Contract 10 "Lifecycle" | Job |
| G4 | Purchase register (books) for the period is loaded and visible | Firm control (source of the books side) | Data |
| G5 | GSTR-2B for the same period is loaded | s.16(2)(aa); r.60 (GSTR-2B) | Data |
| G6 | ITC matched invoice by invoice; each mismatch category explained with what to do | s.16(2)(aa); r.36(4) (ITC only for invoices in GSTR-2B, from 1-1-2022) | Reconciliation |
| G7 | Mismatch actions recorded (follow up with supplier, accept, resolve) with a note | Firm control | Reconciliation |
| G8 | Time limit for claiming ITC (30 November after the financial year, or the annual return if earlier) shown | s.16(4) (as amended by Finance Act 2022) | Reconciliation |
| G9 | Blocked credits (s.17(5)) and the 180-day payment reversal (second proviso to s.16(2); r.37) prompted | s.17(5); s.16(2) second proviso; r.37 | Reconciliation |
| G10 | Books vs GSTR-1 (outward supplies) checked | s.37; r.59 | Returns check |
| G11 | Books vs GSTR-3B and GSTR-1 vs 3B checked; a gap above the limit explained (DRC-01B) | s.39; r.88C (DRC-01B) | Returns check |
| G12 | GSTR-3B ITC vs GSTR-2B checked; excess explained (DRC-01C) | r.88D (DRC-01C) | Returns check |
| G13 | A short payment leads to DRC-03 payment guidance and s.50 interest | s.50; r.142(2) (DRC-03) | Returns check |
| G14 | Unverified statutory values are flagged (rates, limits) and never shown as final | Shared context §1; P0-07 guard | Quality |
| G15 | A reviewer other than the preparer signs off the reconciliation before it goes to the client | Hard rule 3 maker-checker | Review |
| G16 | The client confirms the mismatch list / reconciliation through the client portal | Firm control; contract 6 / P1-03 confirmations | Client |
| G17 | The client is billed from the engagement when the work is done, with maker-checker on the invoice | Contract 10 "Lifecycle" | Billing |

## Script (what the fresher does)

1. PracHub, as the preparer: create an engagement for the UAT client with the GST reconciliation service; follow the setup
   checklist; Start work. Note what was created and whether PracGST is mentioned.
2. PracGST, as the preparer: pick the client (top bar) and May 2025. Purchases: load the synthetic purchase register.
   2B reconciliation: import the synthetic 2B, run, read each category, follow up one mismatch and resolve one.
3. Books vs returns (May 2025): read each check (GSTR-1, 3B, 3B ITC vs 2B) and what to do.
4. Look for a sign-off of the reconciliation by a reviewer (G15), the ITC time limit (G8), blocked credits and 180-day
   reversal (G9).
5. Look for a way to send the mismatch list to the client for confirmation (G16): PracGST, PracVault document requests,
   client portal.
6. Look for how the work reaches billing (G17).

## Run result (2026-11-04, Pass A)

**Score: 13 / 17 after this batch's fix (11 / 17 as first found).** Evidence: `../uat/results-J2.json` (G1-G3 from
`results-HUB.json`, G16 from `results-PORTAL.json`), screenshots `../uat/screenshots/J2-*`, `HUB-j2-*`, `PORTAL-gst-*`.

| Req | Verdict | Defect | Note |
|---|---|---|---|
| G1, G2 | met | | engagement with the GST service, owner and reviewer |
| G3 | **partly** | D-J2-1 | Start work made only a pracworkos job; nothing in PracGST; client found again by hand |
| G4-G7, G10-G14 | met | | books, 2B import, categories explained, follow-up / resolved, books vs GSTR-1 / 3B, DRC-01B, DRC-01C, DRC-03 + s.50, unverified banner |
| G8, G9 | met (partly before fix) | D-J2-2 fixed | s.16(4) time limit, s.17(5) and Rule 37 180-day reversal now in the 2B "What to do" |
| G15 | **partly** | D-J2-3 | no reviewer sign-off of the reconciliation; the GSTR-3B approval exists but is locked while the rate set is unverified (checker got 422) |
| G16 | **partly** | D-J2-4 | no "send to client" in PracGST; only a generic PracVault confirmation item |
| G17 | **missed** | D-J2-1 | no engagement / billing link from PracGST |
