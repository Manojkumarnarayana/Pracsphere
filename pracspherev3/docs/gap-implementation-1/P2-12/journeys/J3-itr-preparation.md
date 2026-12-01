# Journey J3: income-tax return preparation (ITR-2)

Written 2026-11-04 by gap1 P2-12 **before** the run. The fresher uses only what the screens say. Results and the score are
added in the "Run result" section after the run.

**Story.** UAT client `UAT-GAP1-P2-12 Individual` (resident individual: salary, savings interest, dividend, listed equity
sold, synthetic PAN) engages the firm for the AY 2026-27 return. The fresher asks for documents through the client portal,
imports and reconciles AIS, prepares the computation and ITR-2, validates and exports the JSON (never uploaded), gets a
reviewer's approval and the client's approval, records filing, and the firm bills.

## Expert checklist

Statutory references are to the Income-tax Act 1961 and Income-tax Rules 1962 as the expert reads them on 2026-11-04 (AY
2026-27 is still under the 1961 Act); **unverified** until a professional signs off.

| # | Requirement | Source | Phase |
|---|---|---|---|
| T1 | Engagement for the client with the ITR service and fee agreed | Firm control; contract 10 | Engagement |
| T2 | Preparer and a different reviewer named | Hard rule 3 maker-checker | Engagement |
| T3 | A job exists for the engagement and the PracTax return is linked to it (no re-entry of the client) | Contract 10 "Lifecycle" | Job |
| T4 | Documents requested from the client through the portal (Form 16, capital-gains statement, bank interest, AIS download), with the request tied to this return | P1-03 document requests; firm control | Documents |
| T5 | The client can upload / confirm in the portal and staff see the request as done | P1-03; contract 6 | Documents |
| T6 | AIS / TIS / 26AS imported and reconciled with the return; every mismatch resolved or explained | s.285BB (AIS); r.114-I; s.203AA / r.31AB (26AS); CBDT guidance on AIS feedback | Reconciliation |
| T7 | Correct ITR form for the income (ITR-2 with capital gains, no business) | r.12 Income-tax Rules (notified forms for AY 2026-27) | Computation |
| T8 | Regime: new regime default under s.115BAC(1A); the old regime chosen only by the return (no Form 10-IEA without business income) | s.115BAC(1A), (6) | Computation |
| T9 | Capital gains on listed equity under s.112A with grandfathering (FMV 31-1-2018) and the exemption limit; rates for transfers on or after 23-7-2024 | s.112A, s.55(2)(ac); Finance (No. 2) Act 2024 | Computation |
| T10 | Interest u/s 234A/B/C and fee u/s 234F computed where they apply | ss.234A, 234B, 234C, 234F | Computation |
| T11 | Unverified rate set flagged (P0-07 banner) and the computation never shown as final while unverified | Shared context §1; P0-07 guard | Quality |
| T12 | Validation before export (blocking rules stop the export with the reason) | CBDT ITR validation rules (category A/B/D) | Return |
| T13 | ITR JSON produced and marked as not for upload (the software never files) | Firm control; P2-02 | Return |
| T14 | Bank account for refund present (pre-validated) | ITR instructions; s.244A refunds credited to a pre-validated account | Return |
| T15 | A reviewer other than the preparer approves before filing; the preparer cannot approve own work | Hard rule 3 maker-checker | Review |
| T16 | The client approves the computation / draft return before filing (portal confirmation) | Firm control; s.140 (return verified by the assessee) | Client |
| T17 | Filing recorded with the acknowledgement; e-verification within 30 days reminded | s.139; CBDT Notification 5/2022 (e-verification within 30 days) | Filing |
| T18 | The client is billed from the engagement when the work is done, with maker-checker on the invoice | Contract 10 "Lifecycle" | Billing |

## Script (what the fresher does)

1. PracHub, as the preparer: create an engagement for the UAT client with the ITR service; setup checklist; Start work.
2. Client portal: look for a way to request documents for this return (from PracTax, PracVault or PracHub); raise a request
   if one exists; as the client, upload / confirm; check staff see the result.
3. PracTax, as the preparer: ITR tracker > the UAT client's AY 2026-27 return > Prepare. Read the banners; import the
   synthetic AIS; resolve mismatches; enter the capital-gains lot; add the bank account; validate; export JSON.
4. Mark prepared; try to approve own work; reviewer approves; record filing with a UAT acknowledgement number; look for an
   e-verification reminder.
5. Look for a client approval step (T16) and how the work reaches billing (T18).

## Run result (2026-11-04, Pass A)

**Score: 13 / 18 after this batch's fixes (11 / 18 as first found).** Evidence: `../uat/results-J3.json` (T1-T3 from
`results-HUB.json`, T4, T5, T16 from `results-PORTAL.json`), screenshots `../uat/screenshots/J3-*`, `HUB-j3-*`,
`PORTAL-itr-*`, sample export `J3-06-export-sample.json` (NOT FOR UPLOAD).

| Req | Verdict | Defect | Note |
|---|---|---|---|
| T1, T2 | met | | engagement with the ITR service, owner and reviewer |
| T3 | **partly** | D-J3-1 | Start work made only a pracworkos job; nothing in PracTax |
| T4 | **partly** | D-J3-2 | request raised by hand on PracVault > Requests (engagement id pasted, free text); PracTax cannot request documents or tie them to the return |
| T5 | met | | client upload and confirmation (portal calls) seen by staff as received / confirmed |
| T6-T9, T11-T13, T15 | met | | AIS recon (open difference flagged D01), ITR-2 suggested (s.112A gain above Rs 1.25 lakh), s.115BAC default, grandfathering, banner, export locked by A05 then NOT FOR UPLOAD JSON, maker-checker |
| T10 | **partly** | D-J3-6 | 234A / 234F on the tracker; 234B / 234C only on Advance tax |
| T14 | met (partly before fix) | D-J3-5 fixed | A05 now says the refund account must be pre-validated |
| T16 | **partly** | D-J3-3 | client confirms a line of text; computation not attached; filing not checked against it |
| T17 | met (partly before fix) | D-J3-4 fixed | "E-verify by" date and overdue tag on the tracker |
| T18 | **missed** | D-J3-1 | no engagement / billing link from PracTax |
