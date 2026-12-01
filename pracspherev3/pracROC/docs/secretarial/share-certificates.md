# Share Certificates

This document explains share certificates under the Companies Act 2013 and the Companies (Share Capital and Debentures) Rules, 2014, for an engineer new to Indian corporate compliance: issue in Form SH-1, certificate and distinctive numbering, the time limits after allotment or transfer, duplicate and renewed certificates, splitting and consolidation, signing, stamp duty and the SH-2 register. It then maps these to the PR-028 `share_certificates` and `share_certificate_history` tables and endpoints, the link to PR-027 capital transactions, and the gaps. It is for engineers building certificate issue and for reviewers checking that issued certificates are treated as evidence.

> Statutory references are for orientation. Due dates, fees, thresholds and form versions change; the authoritative values must be held in versioned compliance rules and form definitions and verified against current MCA notifications.

## What a share certificate is

Under section 46 a certificate issued under the common seal (if any) or signed by two directors, or by a director and the company secretary where one is appointed, is prima facie evidence of the holder's title to the shares it specifies. For shares held in physical form it is the document the holder presents to transfer the shares. Shares in dematerialised form are evidenced by the depository's records instead, and no certificate is issued. Unlisted public companies must issue securities only in dematerialised form (Rule 9A), and a similar requirement has been extended to private companies other than small companies (Rule 9B) on a phased basis; which entities may still issue physical certificates is therefore a rule.

## Issue in Form SH-1

Orientation, based on Rule 5:

| Element | Requirement |
| --- | --- |
| Authority | Issued under the authority of a resolution of the Board |
| Format | Form SH-1, or as near to it as circumstances admit |
| Contents | Company name and CIN, registered office, certificate number, folio number, holder name(s), class and number of shares, distinctive numbers from and to, nominal value and amount paid up, date of issue |
| Signing | Two directors, or one director and the company secretary where the company has one, with the common seal affixed where the company has a seal; signatures may be printed or engraved only as the rules allow |
| One certificate per | Allotment or transfer to a holder, unless the holder asks for certificates in lots |
| Joint holders | One certificate for all joint holders, delivered to the first-named holder |
| Blank forms | Printed only under Board authority; kept in the custody of the company secretary or another authorised person; forms machine-numbered consecutively and accounted for (Rule 7) |

## Numbering and distinctive numbers

- **Certificate number**: a serial number unique within the company, never reused. Cancelled certificates keep their numbers.
- **Folio number**: identifies the member's account in the register of members (MGT-1); one member, one folio.
- **Distinctive numbers**: each share of a class carries a unique number, and a certificate covers a contiguous range "from" and "to". The ranges of all live certificates of a class must not overlap and, together with dematerialised holdings, must reconcile to the issued capital of that class.
- On a split, consolidation, duplicate or renewal, the old certificate is cancelled and the new certificate references the same distinctive numbers (or the subset it covers).

## Time limits

Section 56(4), orientation values:

| Event | Certificate to be delivered within |
| --- | --- |
| Incorporation (subscribers to the memorandum) | Two months from incorporation |
| Allotment | Two months from allotment |
| Transfer or transmission | One month from receipt of the instrument of transfer (SH-4) or the intimation of transmission |
| Debentures | Six months from allotment |

These periods drive reminders and default tracking; they must be compliance rules keyed on the source event date, not constants.

## Duplicate and renewed certificates

Rule 6, orientation:

- **Duplicate**: issued when the original is proved to have been lost or destroyed, on terms as to evidence and indemnity the Board thinks fit, and on payment of any fee the rules allow.
- **Renewed**: issued in exchange for a certificate that is defaced, mutilated or torn, or whose space on the back for recording transfers is fully used, on surrender of the original.
- **Split and consolidation**: a holder may ask for one certificate to be split into several, or several to be consolidated into one; the originals are surrendered and cancelled and new certificates issued for the same distinctive numbers. Listed companies issue split or consolidated certificates in marketable lots.
- Duplicate and renewed certificates are issued under Board authority and stamped or marked as duplicate or renewed. Each one is entered in the register of renewed and duplicate share certificates in Form SH-2 (Rule 6(3)), recording the original certificate number, the new certificate number, the distinctive numbers, the reason and the Board resolution date. Particulars of every certificate issued are also recorded against the member in the register of members.
- Issuing a duplicate with intent to defraud is an offence under section 46(5).

## Stamp duty

Stamp duty on the issue of shares and on their transfer is levied under the Indian Stamp Act, 1899 as amended with effect from 1 July 2020, with collection arrangements that differ between dematerialised and physical securities and between states. For a physical transfer, the duty is paid on the instrument of transfer (SH-4) before registration. Rates and collection mechanisms are rules, not constants.

## How PracROC models this

### Tables (PR-028, migration `0028_share_certificates`, revises `0027_share_capital`)

`share_certificates` (`backend/app/models/share_certificate.py`):

| Column | Notes |
| --- | --- |
| `tenant_id`, `entity_id` | Indexed, cascade on delete |
| `capital_profile_id` | Foreign key to `share_capital_profiles` (cascade) |
| `share_class_id` | Foreign key to `share_classes` (`ondelete="RESTRICT"`) |
| `holder_name`, `holder_reference_type`, `holder_reference_id` | Holder name required; reference is a free-text pointer, not a foreign key to PR-010 shareholders |
| `certificate_number`, `folio_number` | Unique constraint `uq_share_certificate_tenant_entity_number` on (`tenant_id`, `entity_id`, `certificate_number`) |
| `number_of_shares` | Numeric(20, 4), required |
| `distinctive_from`, `distinctive_to` | `String(100)`, not numeric; no range check |
| `issue_date`, `cancellation_date` | Dates |
| `certificate_type` | Default `ORIGINAL`, upper-cased free text |
| `status` | Default `ISSUED`, upper-cased free text |
| `source_transaction_id` | Foreign key to `share_capital_transactions` (`ondelete="SET NULL"`) |
| `source_reference_type`, `source_reference_id`, `document_reference`, `notes` | Free text |

`share_certificate_history` (`backend/app/models/share_certificate_history.py`): `certificate_id`, `event_type`, `from_status`, `to_status`, `event_at`, `related_reference_type`, `related_reference_id`, `notes`; no actor column.

The dashboard page offers `STATUSES = ['ISSUED', 'PENDING_SIGNATURE', 'CANCELLED', 'SURRENDERED']` and `CERTIFICATE_TYPES = ['ORIGINAL', 'DUPLICATE', 'RENEWED', 'SPLIT', 'CONSOLIDATED']` (`frontend/src/pages/share-certificates/ShareCertificatesDashboardPage.tsx`); the backend accepts any string.

### Endpoints (`backend/app/api/v1/share_certificates.py`, prefix `/api/v1`)

| Method | Path | Behaviour as built |
| --- | --- | --- |
| GET | `/share-certificates` | Filters `q` (holder, certificate, folio, distinctive numbers), `entity_id`, `share_class_id`, `status`; ordered by `issue_date` desc |
| POST | `/share-certificates` | `require_admin`; `validate_links` checks entity, capital profile of that entity, share class of that profile and, if given, a capital transaction of that profile (400 on mismatch); 409 `Certificate number already exists for entity`; history `CERTIFICATE_CREATED` |
| GET | `/share-certificates/{certificate_id}` | Tenant-scoped 404 |
| PATCH | `/share-certificates/{certificate_id}` | `require_admin`; can change `folio_number`, `distinctive_from`, `distinctive_to`, `cancellation_date`, `certificate_type`, `status`, source references, `document_reference`, `notes`; history `STATUS_CHANGED` only when status changes |
| GET / POST | `/share-certificates/{certificate_id}/history` | Manual history rows can be posted by an admin |

### Link to PR-027

`share_capital_transactions` (`backend/app/models/share_capital_transaction.py`) records allotments and transfers with `transaction_type` (the UI uses values such as `ALLOTMENT`, `PRIVATE_PLACEMENT`, `RIGHTS_ISSUE`, `BONUS_ISSUE`, `ESOP_ALLOTMENT`, `TRANSFER`), `from_shareholder_id`, `to_shareholder_id`, `folio_number`, `certificate_number`, `distinctive_numbers` (String(500)), `instrument_status` (UI values `NOT_RECEIVED`, `SH-4 RECEIVED`, `SH-4 EXECUTED`, `STAMPED`, `VERIFIED`), `stamp_duty` and `resolution_id`. A certificate can point back to its transaction through `source_transaction_id`, but nothing creates a certificate when a transaction is approved, and the transaction's own `certificate_number` and `distinctive_numbers` are not reconciled with `share_certificates`.

### Frontend

| Hash route | Page | State |
| --- | --- | --- |
| `#share-certificates` | `ShareCertificatesDashboardPage.tsx` | Wired: lists and filters certificates, exports CSV, records a certificate (`createShareCertificate`, default status `PENDING_SIGNATURE`), marks issued or cancels (`updateShareCertificate`; cancel sets `cancellation_date` to today) |
| `#share-certificates/<uuid>` | `ShareCertificateDetailsPage.tsx` | Wired read-only: `getShareCertificate`, `listShareCertificateHistory` |

Client functions are in `frontend/src/api/shareCertificates.ts`. Mock screen `specs/mockscreens/05-share-capital/5.3 share-certificates.png` (prompt `specs/mockscreens/prompts/05-share-capital/share-certificates.md`) asks for signatories, print availability and actions Generate, Print, Issue Duplicate and Renew; none of those exists.

## Gaps

1. **No generation or printing.** There is no SH-1 template, no PDF output and no blank-form custody; `document_reference` is a free string rather than an immutable document version (PR-013).
2. **Numbering is not controlled.** Certificate numbers are typed in (uniqueness per entity is the only check); distinctive numbers are strings with no overlap check, no contiguity check and no reconciliation to `share_classes.issued_shares`.
3. **Duplicate, renewal, split and consolidation are labels.** `certificate_type` records the kind, but there is no link from a new certificate to the cancelled original, no Board-resolution reference, and no SH-2 register entry (PR-026 entries are never written).
4. **No time-limit tracking.** Nothing computes the section 56(4) delivery deadline from the allotment or transfer date in PR-027.
5. **Issued certificates remain editable.** PATCH can change distinctive numbers and folio on an `ISSUED` certificate without a history row (history is written only on status change); there is no actor, no maker-checker for signing, and authorization is the local `require_admin` role check.
6. **Holder not linked.** `holder_reference_id` is not validated against PR-010 shareholders, and the demat-only rules (Rules 9A and 9B) are not checked before a physical certificate is recorded.

## Related

- Specs: [`../../specs/PR-028-share-certificates/README.md`](../../specs/PR-028-share-certificates/README.md), [`../../specs/PR-027-share-capital/README.md`](../../specs/PR-027-share-capital/README.md), [`../../specs/PR-026-statutory-registers/README.md`](../../specs/PR-026-statutory-registers/README.md), [`../../specs/PR-010-shareholders/README.md`](../../specs/PR-010-shareholders/README.md), [`../../specs/PR-013-documents/README.md`](../../specs/PR-013-documents/README.md)
- Sibling docs: [`statutory-registers.md`](statutory-registers.md), [`resolutions.md`](resolutions.md)
- ROC: [`../roc/capital-events.md`](../roc/capital-events.md)

_Last reviewed: 2026-10-03 (static review of the working tree)._
