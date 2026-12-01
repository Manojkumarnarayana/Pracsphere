# Statutory Registers

This document explains the statutory registers an Indian company keeps under the Companies Act 2013 and its rules, for an engineer new to Indian corporate compliance: which registers exist and in which form, what an entry contains, how entries are authenticated, who may inspect them and how long they are preserved. It then maps these to the PR-026 `statutory_registers`, `statutory_register_entries` and `statutory_register_history` tables and endpoints, explains how entries should be driven by corporate events from other modules, and lists the gaps. It is for engineers building register maintenance and for reviewers checking that registers are evidence rather than editable notes.

> Statutory references are for orientation. Due dates, fees, thresholds and form versions change; the authoritative values must be held in versioned compliance rules and form definitions and verified against current MCA notifications.

## Why registers matter

Registers are the company's permanent books of record for members, securities, charges, directors and specified transactions. Annual returns (MGT-7 / MGT-7A), event filings and due-diligence reviews are prepared from them, and inspection rights make them visible to members and regulators. In the PracROC core flow, "Statutory register update" follows "SRN / challan / acknowledgement": once a corporate event is approved and filed, the matching register entry is written.

## The registers

Form numbers below are the prescribed formats under the rules named; they are orientation and must be held as versioned register definitions.

| Register | Form | Provision (orientation) | Typical entry |
| --- | --- | --- | --- |
| Register of members | MGT-1 | Section 88; Rule 3, Companies (Management and Administration) Rules, 2014 | Member name, address, folio, class and number of shares, distinctive numbers, date of becoming and ceasing to be a member, transfers and transmissions, nominations, pledges |
| Register of debenture holders and other security holders | MGT-2 | Section 88; Rule 4 | Holder, series, amount, transfers |
| Register of renewed and duplicate share certificates | SH-2 | Section 46; Rule 6(3), Companies (Share Capital and Debentures) Rules, 2014 | Original and new certificate numbers, reason, date (see `share-certificates.md`) |
| Register of sweat equity shares | SH-3 | Section 54; Rule 8 | Allottee, number, price, lock-in |
| Register of employee stock options | SH-6 | Section 62(1)(b); Rule 12 | Grant, vesting, exercise, lapse |
| Register of shares or other securities bought back | SH-10 | Section 68; Rule 17 | Date of buy-back, number, consideration, mode, date of extinguishment |
| Register of charges | CHG-7 | Section 85; Rule 10, Companies (Registration of Charges) Rules, 2014 | Charge-holder, property charged, amount, creation, modification and satisfaction dates, CHG-1 / CHG-4 SRNs |
| Register of loans, guarantees, security and acquisitions | MBP-2 | Section 186; Rule 12, Companies (Meetings of Board and its Powers) Rules, 2014 | Counterparty, amount, purpose, Board or members' approval date |
| Register of investments not held in the company's own name | MBP-3 | Section 187; Rule 14 | Investment, nominee holder, reason |
| Register of contracts or arrangements with related parties | MBP-4 | Section 189; Rule 16 | Contract, related party, nature of interest, approval dates; MBP-1 disclosures of interest are the input |
| Register of directors and KMP and their shareholding | No separate form; particulars in Rule 17 | Section 170 | Director or KMP name, DIN or PAN, appointment and cessation, securities held in the company and related bodies |
| Register of significant beneficial owners | BEN-3 | Section 90; Rule 5, Companies (Significant Beneficial Owners) Rules, 2018 | SBO particulars from BEN-1 declarations; BEN-2 is the return filed with the Registrar |
| Register of share transfers | Not a prescribed form under the 2013 Act | Section 56 process; commonly kept as a working register | SH-4 instrument, transferor, transferee, stamp duty, Board approval date |
| Register of deposits | Prescribed under the Companies (Acceptance of Deposits) Rules, 2014 | Chapter V | Depositor, amount, dates, repayment |

Note that MBP-1 is a director's notice of interest, not a register, although the PracROC mock screens call it an "MBP-1 Register".

## Entries and authentication

- An entry records the event, the date, the party, the quantities and the authority (Board resolution, transfer instrument, filing reference).
- Entries are made within the period the rules prescribe (often seven days of the Board's approval for members and transfers; orientation only).
- Entries are authenticated by the company secretary or another person authorised by the Board, recording the date of the Board resolution where relevant. In electronic registers (the electronic-records provisions of the Companies (Management and Administration) Rules, 2014, Rules 27 and 28 as orientation) the system must log every entry with date and time, and must not allow an entry to be altered except by a subsequent, authenticated correcting entry.
- Corrections do not erase: the original entry remains and a later entry records the correction and its authority. Rectification by order of the Tribunal (section 59) is recorded the same way.

## Inspection and preservation

- Registers are kept at the registered office. The register of members and the related registers and returns may instead be kept at another place in India where more than one-tenth of the members reside, if approved by special resolution (section 94(1), orientation).
- Members, debenture holders and other security holders may inspect during business hours without fee and obtain extracts or copies on payment of the prescribed fee; some registers (for example MBP-4) are open to members, while others are open only to directors or regulators.
- Preservation (orientation): the register of members (with its index) and the register of charges are preserved permanently; other registers are preserved for the period the relevant rule prescribes, often counted from the last entry or the end of the related arrangement. Retention values belong in versioned rules.

## How entries should be driven from events

```text
Source module event (approved, filed)            Register entry
-----------------------------------------         ------------------------------------------
PR-027 allotment transaction (status FILED)  -->  MGT-1 entries per allottee; SH-3 / SH-6 if sweat equity / ESOP
PR-027 transfer transaction + SH-4 verified  -->  MGT-1 transfer entries; transfer register entry
PR-027 buy-back                              -->  SH-10 entry; MGT-1 cancellation entries
PR-028 duplicate / renewed certificate       -->  SH-2 entry
Charge creation / modification / satisfaction -> CHG-7 entry (with CHG-1 / CHG-4 SRN from PR-022)
PR-009 appointment / cessation / holding     -->  Register of directors and KMP entry
PR-010 BEN-1 declaration accepted            -->  BEN-3 entry
Board-approved loan / investment / RPT       -->  MBP-2 / MBP-3 / MBP-4 entry, citing the PR-025 resolution
```

Each generated entry should carry `source_reference_type` and `source_reference_id` pointing at the originating record, be created by a service in the same transaction as the source status change (or by an event handler), and be reviewed before it becomes final. None of this automation exists yet.

## How PracROC models this

### Tables (PR-026, migration `0026_statutory_registers`, revises `0025_resolutions_minutes`)

| Table | Model file | Key columns |
| --- | --- | --- |
| `statutory_registers` | `backend/app/models/statutory_register.py` | `tenant_id`, `entity_id`, optional `financial_year_id` (`ondelete="SET NULL"`), `register_code` (indexed), `register_type`, `register_name`, `statutory_reference`, `status` (default `ACTIVE`), `notes`; unique constraint `uq_statutory_register_tenant_entity_code` on (`tenant_id`, `entity_id`, `register_code`) |
| `statutory_register_entries` | `backend/app/models/statutory_register_entry.py` | `register_id` (cascade), `entry_number`, `effective_date`, `party_name`, `party_reference_type`, `party_reference_id`, `entry_type`, `payload_json` (Text, must be a JSON object), `source_reference_type`, `source_reference_id`, `sort_order`, `status` (default `ACTIVE`), `notes` |
| `statutory_register_history` | `backend/app/models/statutory_register_history.py` | `register_id`, `event_type`, `from_status`, `to_status`, `event_at`, `related_reference_type`, `related_reference_id`, `notes`; no actor column |

The design is generic: one register row per entity and code, with entries whose register-specific fields live in `payload_json`. `register_code` and `register_type` are upper-cased free text; tests use `MGT-1` / `MEMBERS` and `CHG-7` / `CHARGES`. There is no catalogue of register definitions and no schema for each register's `payload_json`.

### Endpoints (`backend/app/api/v1/statutory_registers.py`, prefix `/api/v1`)

| Method | Path | Behaviour as built |
| --- | --- | --- |
| GET | `/registers` | Filters `entity_id`, `register_type`, `register_code`, `status` |
| GET | `/registers/summary` | Adds `entry_count`, `entry_status_counts`, `entry_source_counts`, `last_activity_at` in two queries |
| GET | `/register-entries` | Entries across registers; repeatable `register_code` and `register_type`, plus `entity_id` and `status` |
| POST | `/registers` | `require_admin`; entity and financial year must belong to the tenant; 409 `Register code already exists for this entity`; history `REGISTER_CREATED` |
| GET / PATCH | `/registers/{register_id}` | PATCH writes `STATUS_CHANGED` on status change |
| GET / POST | `/registers/{register_id}/entries` | POST validates `payload_json` (400 when not a JSON object) and writes `ENTRY_ADDED` with `related_reference_type="REGISTER_ENTRY"` |
| PATCH | `/register-entries/{entry_id}` | Updates `party_name`, `effective_date`, `payload_json`, source reference, `status`, `notes` in place; writes `ENTRY_UPDATED` whose `notes` holds the replaced values as JSON; no history when nothing changed |
| GET | `/register-entries/{entry_id}/history` | History rows for one entry |
| GET / POST | `/registers/{register_id}/history` | Manual history rows can be posted by an admin |

There is no delete endpoint for registers or entries. Behaviour is covered by tests such as `test_updating_an_entry_keeps_what_was_replaced` and `test_entry_writes_require_admin` in `backend/tests/test_meetings_registers_llp.py` (not executed in this review).

### Frontend

| Hash route | Page | State |
| --- | --- | --- |
| `#registers` | `frontend/src/pages/registers/RegistersDashboardPage.tsx` | Wired read-only (`listRegisterSummaries`, `listEntities`): register list with entry counts, a detail panel, and a menu that opens the MGT-1, MBP-1 and CHG-7 pages |
| `#registers/<uuid>` | `frontend/src/pages/registers/RegisterDetailsPage.tsx` | Wired read-only (`getStatutoryRegister`, `listStatutoryRegisterEntries`, `listStatutoryRegisterHistory`) |
| `#registers/mgt-1`, `#registers/mbp-1`, `#registers/chg-7` | `Mgt1RegisterPage.tsx`, `Mbp1RegisterPage.tsx`, `Chg7RegisterPage.tsx` | Wired: each passes a `RegisterConfig` to the shared `frontend/src/pages/registers/components/RegisterView.tsx`, which lists entries (`listRegisterEntries({ register_code })`, `listRegisterSummaries`) and adds an entry through a modal. On first entry for an entity it creates the register (`createRegister`) with the page's code, type, name and statutory reference, then calls `createRegisterEntry` with register-specific fields serialised into `payload_json`. There is no edit action |

The page configurations hard-code the register definitions in the UI: MGT-1 uses `register_type` `MEMBERS`, entry type `MEMBER` and statuses `ACTIVE`, `PENDING_UPDATE`, `CEASED`; MBP-1 uses `DIRECTOR_INTERESTS`, `DISCLOSURE` and `PENDING`, `RECEIVED`, `EXPIRED`; CHG-7 uses `CHARGES`, `CHARGE` and `OPEN`, `MODIFIED`, `SATISFIED`, `CLOSED`. Client functions live in `frontend/src/api/statutoryRegisters.ts`. Mock screens: `specs/mockscreens/09-registers/9.1 chg-7-register.png`, `9.2 mbp-1-register.png`, `9.3 register-of-members-mgt-1.png`, `9.4 registers-dashboard.png`, with prompts in `specs/mockscreens/prompts/09-registers/`. Separately, the PR-010 endpoint `GET /api/v1/shareholders/register` returns a computed member listing used by the share-capital and certificate pages; it does not read or write `statutory_register_entries`.

## Gaps

1. **No event-driven entries.** No module writes `statutory_register_entries`; a grep of `backend/app` finds the models used only by their own router. Allotments, transfers, certificates, charges and director changes do not update any register.
2. **Entries are editable in place.** PATCH overwrites the live entry and keeps the previous values only as JSON text in a history row; the electronic-register model of correcting entries with authentication is not implemented, and there is no authenticated-by or authenticated-at field.
3. **No register catalogue.** Register codes, names, statutory references, required fields and retention are typed per entity rather than loaded from a versioned definition, and `payload_json` is unvalidated beyond being an object.
4. **No inspection or extract support.** No inspection log, no member-facing extract, no export in the prescribed format.
5. **Only three register screens, defined in UI code.** The MGT-1, MBP-1 and CHG-7 pages hold their register code, statutory reference, fields and status lists in front-end configuration rather than a versioned definition, entries are entered by hand (no edit), and there is no UI for SH-2, SH-3, SH-6, SH-10, MBP-2, MBP-3, MBP-4, BEN-3 or the directors' register, and no charges module (`backend/app/api/v1/charges.py` is a placeholder).
6. **Audit and authorization.** History has no actor and accepts manual events; there is no central audit log; writes use the local `require_admin` role check.

## Related

- Specs: [`../../specs/PR-026-statutory-registers/README.md`](../../specs/PR-026-statutory-registers/README.md), [`../../specs/PR-027-share-capital/README.md`](../../specs/PR-027-share-capital/README.md), [`../../specs/PR-028-share-certificates/README.md`](../../specs/PR-028-share-certificates/README.md), [`../../specs/PR-010-shareholders/README.md`](../../specs/PR-010-shareholders/README.md), [`../../specs/PR-009-directors-kmp/README.md`](../../specs/PR-009-directors-kmp/README.md), [`../../specs/PR-022-srn-challan-ack/README.md`](../../specs/PR-022-srn-challan-ack/README.md)
- Sibling docs: [`share-certificates.md`](share-certificates.md), [`resolutions.md`](resolutions.md), [`meetings.md`](meetings.md)
- ROC and architecture: [`../roc/capital-events.md`](../roc/capital-events.md), [`../roc/charge-events.md`](../roc/charge-events.md), [`../architecture/event-driven-design.md`](../architecture/event-driven-design.md)

_Last reviewed: 2026-10-03 (static review of the working tree)._
