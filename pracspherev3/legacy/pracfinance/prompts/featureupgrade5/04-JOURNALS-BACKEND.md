# Part 04 - Manual journals: header, numbering, maker-checker, reversal, recurring (request Phase 4 backend) - closes GAP-ACC-09 (journals), GAP-ACC-11

## 4.1 Header fields + numbering (one commit, migration)
- Additive columns on `journals`: `voucher_type` (`journal|adjustment|reversal|opening|system`, NULL = system for existing sub-module journals - do not back-fill meaning that is not there), `voucher_number`, `narration`, `reference`, `created_by`. Attachments: link table to the existing platform documents store (`app/platform/documents`), no new file store.
- Journal numbering: a series per entity + voucher_type + FY, gap-free, reusing the pattern of `pam_voucher_sequences` / `billing_sequences` and the `number_format` tokens (`numbering_logic.py` - reuse, do not copy). Default formats e.g. `JV/{fy_short}/{n}`; configurable per entity (perm `setup.manage`).
- Number assigned **at posting**, inside the posting transaction (no gaps on rejected drafts).

## 4.2 Drafts and maker-checker (one commit)
- Posted journals stay immutable, so pending approval is a separate record: `manual_journal_drafts` (header + lines JSON or a lines table, status `draft|pending_approval|approved|rejected|posted|cancelled`, created_by, approved_by, reasons). Approval via `app/platform/approvals` (`ensure_policy` / `request_approval` / `decide` / `consume`) - reuse, as PAM vouchers do.
- Policy per entity: `always` | `above_amount` (threshold, Decimal) | `off`. Default `off` (today's behaviour: posting with `accounting.post` posts at once) - record the decision.
- Approver != creator (server side). Narration required for manual journals (new drafts and the posting endpoint; existing API clients that send none get 422 - check every caller of `POST /accounting/journals` in the repo first, including `apps/ledger` and any scripts, and update them).
- Period status shown on the draft (GL + GL "module" status for the date) and re-checked at approval/posting (Part 01 rules).
- Endpoints under `/api/v1/accounting/journal-drafts` (list/create/update/submit/approve/reject/cancel/post), permissions `accounting.post` (maker) and new `accounting.journal.approve` (checker, granted like `close.approve`).

## 4.3 Reverse, auto-reverse, copy, recurring (one commit)
- `POST /accounting/journals/{id}/reverse` `{reason, date?}` over the existing `reverse_entry` (perm `accounting.reverse`), voucher_type `reversal`, linked both ways.
- Auto-reversing: a draft flag `auto_reverse_on` (default = 1st of next period); the reversal is created by the existing job worker (`app/workers`, `platform/jobs`) as a **draft for a person to post** or posted automatically? Ledger reversals are internal (not Tally), so automatic posting is allowed - but it must respect period status and fail visibly (Finance Home work-queue item) when the period is closed. Document.
- Copy: creates a new draft from a journal.
- Recurring: `manual_journal_templates` (monthly schedule, start/end, day of month) producing drafts (not posted) each month via the job worker; drafts follow the approval policy. Document the choice (drafts, not auto-post).

## 4.4 Journal list (one commit)
- `GET /accounting/journals` gains cursor paging (keyset over `(effective_date, id)`, `next_cursor`, same style as GAP-BNK-03's `/bank/transactions`) and filters: from/to, source module, status, voucher_type, created_by, amount min/max, `q` (number, narration, reference, source id). Old call shape (`limit` only, plain list) unchanged.

Tests: numbering gap-free under concurrency (two sessions), number on posting only, policy always/above/off, creator cannot approve, approval re-checks period, reverse endpoint links, auto-reverse job respects closed period, recurring generates one draft per month idempotently, list paging/filters, old list shape unchanged.
