# Parts 02 + 03 - APPROVED data model (2026-10-19)

The user approved this design. Build Parts 02 and 03 to it. Where it differs from 02/03 prompt text, this file wins.

## User decisions
1. Approved as proposed: keep the bank line's existing `matched_source` pointer (the Dr Bank line of the original suspense journal); link lines to clears through `bank_suspense_clears.bank_transaction_id` and `receipts.bank_transaction_id`. Do NOT re-point matched_source.
2. Walk-in small UPI credits: clear by **reclass to a retail sales ledger** (Dr Suspense / Cr retail sales account chosen per entity setting `walkin_sales_account_id`), not receipts to RETAIL. GST on these is handled separately (out of scope; note it in docs). Bulk = one batch row + one approval, one reclass clear per bank line (each line <= `walkin_bulk_max_line_amount`). A single journal per batch is acceptable if it keeps one `bank_suspense_clears` row per line pointing at it; choose and document.
3. Include the one-off **repair script** that links the 702 unlinked small UPI bank lines to their 5 lump-sum journals (dry run first, `--apply` separately, audit event `bank.suspense_link.repair`). Write and test it; do NOT run `--apply` on the dev DB - report the dry-run output only.
4. NOT in scope now: void_receipt refactor, director payer deny-list. (Leave void_receipt behaviour as is; the new clear-reverse path uses `reverse_entry` itself.)
5. Approval: entity setting `suspense_clear_approval` default `off`; the manual test script sets NIVAH to `always` (do not change dev data yourself).

## Facts (from read-only inspection of code + dev data)
- 42 suspense-backed credits (Rs 5,14,970, 7 Apr - 6 Sep 2026) are `status='matched'`, `matched_source_type='journal_line'` -> Dr 1302 IDFC line of a `nivah.import` journal whose other line is Cr 1309 Suspense. E.g. U USHA 56,340 (15 Aug), PENTARED 30,000 + 13,872, SIRAM SA 13,000 (31 Jul).
- 707 small UPI credits (Rs 1-100, total Rs 13,432) were posted as 5 lump-sum journals ("N small UPI credits ... first seq ..."): 40/54/159/451/3 lines = Rs 570/810/2,261/9,751/40. Only 5 lines carry `journal_id`; 702 are `staged` with no link.
- Total open suspense credits 749 = Rs 5,28,402 (= credits to 1309). Suspense also holds 135 debits (Rs 6,66,815.67) - out of scope for Part 03.
- IDFC narrations: `UPI/CR/<rrn>/<name, 8 chars>/<bank>/<upi handle, 7 chars>/<remark>`; names and handles are truncated.
- `pam_party_map` (`automate/models.py:336-353`) maps party -> ledger account, not customer; aliases are new.
- Suspense account detection today is a name/tag heuristic (`bank/feed.py:84-91`).

## Migration 142_customer_payer_aliases.sql (Part 02)
```sql
CREATE TABLE IF NOT EXISTS customer_payer_aliases (
  id varchar(36) PRIMARY KEY,
  organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
  legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
  customer_id varchar(36) NOT NULL REFERENCES customers(id),
  alias_type varchar(12) NOT NULL,
  value varchar(200) NOT NULL,
  normalized_value varchar(200) NOT NULL,
  source varchar(10) NOT NULL DEFAULT 'manual',
  source_ref varchar(120),
  active boolean NOT NULL DEFAULT true,
  created_by_user_id varchar(36) REFERENCES security_users(id),
  created_at timestamptz NOT NULL DEFAULT now(),
  deactivated_at timestamptz,
  deactivated_by_user_id varchar(36) REFERENCES security_users(id),
  deactivation_reason text,
  CONSTRAINT ck_customer_payer_aliases_type CHECK (alias_type IN ('name','upi_id','account_no','ifsc_name')),
  CONSTRAINT ck_customer_payer_aliases_source CHECK (source IN ('manual','learned','import')),
  CONSTRAINT ck_customer_payer_aliases_norm CHECK (btrim(normalized_value) <> ''),
  CONSTRAINT ck_customer_payer_aliases_deact CHECK (active OR deactivated_at IS NOT NULL)
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_customer_payer_aliases_active
  ON customer_payer_aliases (legal_entity_id, alias_type, normalized_value) WHERE active;
CREATE INDEX IF NOT EXISTS ix_customer_payer_aliases_customer
  ON customer_payer_aliases (legal_entity_id, customer_id, active);
CREATE INDEX IF NOT EXISTS ix_customer_payer_aliases_prefix
  ON customer_payer_aliases (legal_entity_id, alias_type, normalized_value varchar_pattern_ops) WHERE active;
```
Service checks customer belongs to the entity (DB cannot). Re-check the next free migration number before writing - other sessions may have claimed 142/143.

## Normaliser / parser (Part 02)
- `modules/billing/payer_aliases_logic.py`: `normalize_alias(alias_type, value)`; reuse `classify_logic.key_of` and `LEGAL_SUFFIXES`.
  - name: lower, punctuation -> space, collapse, strip channel prefixes (upi/cr/<digits>/, neft-, imps/, rtgs/, by transfer, m/s, ms) and trailing legal suffixes.
  - upi_id: lower, no spaces; keep full local@handle, else bare 7-char local part.
  - account_no: digits only. ifsc_name: `<IFSC upper, ^[A-Z]{4}0[A-Z0-9]{6}$>|<normalised name>`.
- `parse_payer(narration)` next to `classify_logic.counterparty_of`, handling UPI/CR, IMPS, NEFT, RTGS, CASH DEPOSIT BY shapes.
- Lookup order: upi_id exact -> account_no -> ifsc_name -> name exact -> name prefix (truncated 8-char names) only if it yields exactly one customer. Ambiguous -> suggestion only, never an action.
- Script `backend/scripts/payer_aliases_from_notes.py --entity ... --dry-run|--apply`: regex `\bbank payer\s+(?P<name>[^;\n"]+)`, `source='import'`, `source_ref='customer_notes'`, one audit event `billing.payer_alias.import`. Expected NIVAH dry run: create AHOO->sos restaurants, KK_KITCHEN->sree home foods, ANTHM->bartist brewing; ambiguous: ARTISAN, KRISHNA_GODAVARI, NISAR. Do not --apply on dev DB.
- Classification hook in `automate/bank/classify.py` before rule/history/LLM steps: alias hit on a line not yet booked -> DRAFT receipt (`settlement_kind='bank'`, `bank_transaction_id` set), never posted; alias hit on a suspense-backed line -> suggested clear in the workbench; miss -> unchanged.

## Migration 143_bank_suspense_clearing.sql (Part 03)
(a) `billing_settlement_accounts` (id, organisation_id, legal_entity_id, account_id, kind 'suspense'|'director', label, active, created_by_user_id, created_at; UNIQUE (legal_entity_id, account_id); partial unique one active 'suspense' per entity). `feed.suspense_account_condition` prefers it, falls back to the heuristic.
(b) `receipts`: `settlement_kind varchar(10) NOT NULL DEFAULT 'bank'` (backfill 'cash' where payment_mode='cash'; CHECK in bank/cash/suspense/director); `bank_transaction_id varchar(36) REFERENCES bank_transactions(id)`; unique partial index `uq_receipts_bank_txn_live` on bank_transaction_id WHERE NOT NULL AND status <> 'void'.
(c) `bank_suspense_clear_batches` (id, org, entity, clear_type, customer_id, target_account_id, line_count, total_amount numeric(20,6), status pending_approval|posted|rejected, approval_request_id, requested_by_user_id, created_at, posted_at; CHECK counts > 0).
(d) `bank_suspense_clears`: id, org, entity, clear_type customer_receipt|reclass|director_receipt, batch_id, bank_transaction_id (NULL only for director_receipt), suspense_account_id, suspense_journal_line_id, amount numeric(20,6) >0, currency, clear_date, customer_id, receipt_id, target_account_id, reason, plan_json jsonb, payer_hint_json jsonb, status pending_approval|posted|rejected|reversed, journal_id, reversal_journal_id, approval_request_id, requested/posted/reversed by+at, reverse_reason, created_at, updated_at. Shape CHECK: customer_receipt needs customer + bank txn; reclass needs target + bank txn + reason >= 3 chars; director_receipt needs customer + target and no bank txn. posted/reversed need journal_id. Partial unique `uq_bank_suspense_clears_live_txn` on bank_transaction_id WHERE NOT NULL AND status IN ('pending_approval','posted'). Indexes on (entity,status,clear_date desc), batch_id, receipt_id.
(e) Permissions + role grants (below).
Entity settings via `pam_settings` (pattern `automate/bank/settings.py`): `suspense_clear_approval` off|always|above (default off), `suspense_clear_approval_above` "0.00", `suspense_clear_allow_self_approval` false, `walkin_bulk_max_line_amount` "100.00", `walkin_sales_account_id` none.

## Posting
Receipt service changes (`invoicing_service.py`):
- `validate_settlement_account` (814-825) gains `allowed_kinds` (default {'bank','cash'}); suspense/director looked up in `billing_settlement_accounts`; director may be a liability. Persist `receipt.settlement_kind`; `post_receipt` validates against it.
- Generic `POST /billing/receipts` and `/receipts/{id}/post` refuse settlement_kind suspense/director.
- `commit: bool = True` on `create_receipt`, `post_receipt`, `_post`, passing `commit=False` to `post_journal` (supports savepoint+flush, `accounting/service.py:24,113-130`). Existing callers unchanged.
- Reference = bank line reference (RRN/UTR); payment_mode from `classify_logic.channel_of`.

Customer clear, one transaction: lock bank line (`lines.find_line(lock=True)`); check entity, credit, suspense-backed (`feed._suspense_clause`), no live clear; insert clear; create receipt settlement_kind='suspense', settlement account = suspense, bank_transaction_id set; post (Dr Suspense / Cr AR per invoice, Cr Advance, remainder unapplied); set clear journal/receipt/status; audit; single commit. Original journal and matched_source untouched. Receipt date defaults to bank line date; if period closed, user picks a date.

Director receipt: receipt settlement_kind='director', account from `billing_settlement_accounts` -> Dr Director Loan / Cr AR. No bank line.

Reclass: one journal via `post_entry` (commit=False), source_type `bank.suspense-reclass`, source_id clear id, idempotency `bank.suspense-clear:<clear_id>`. Reason required. Refuse targets: suspense itself, bank/cash ledgers, billing/payables control accounts (`automate/vouchers/control.py` BILLING_FIELDS).

Walk-in bulk: see decision 2.

Feed: derived status `cleared`; `suspense` = suspense-backed AND no live clear (`feed.py:27-30,119-128`).

Guards: the two partial unique indexes + service check under FOR UPDATE; IntegrityError -> 409 (pattern `bank/service.py:247-251`).

## Idempotency / approvals / audit
- Reuse `modules/automate/idempotency.py` `run_idempotent` + `idempotency_key_header` on `pam_idempotency_keys`. Scopes: bank.suspense.clear, .clear_batch, .director_receipt, .approve, .reverse. Translate IdempotencyConflictError to 409.
- Approvals like `automate/vouchers/posting.py:105-114`: `ensure_policy(code='bank.suspense_clear', resource_type='bank.suspense_clear', action='post', required_permission='bank.suspense.approve', prevent_self_approval=not allow_self)`, `request_approval`, `decide`, `consume`, post in same txn. Pending writes NO draft receipt (plan in plan_json). Reject frees the line.
- Audit (`platform/audit/writer.py record_audit`): billing.payer_alias.create/deactivate/import; bank.suspense_clear.request/approve/reject/post/reverse; bank.suspense_batch.request/approve/reject/post; bank.suspense_link.repair.

## Undo
`POST /bank/suspense/clears/{id}/reverse` (reason + Idempotency-Key): `reverse_entry` the receipt journal + any `billing.receipt-application` journals, or the reclass journal; unwind sub-ledger like `void_receipt` but soft (no hard delete of allocations in the new path); receipt -> void; clear -> reversed with reversal_journal_id; audit. Line returns to suspense automatically.

## Permissions
- New: `bank.suspense.clear` (maker), `bank.suspense.approve` (checker + reverse). Insert with ON CONFLICT (code) DO UPDATE.
- Routes (marker overrides in `authorization_enforcement.py:137-220`; first matching segment wins, so use verb segments): POST /bank/suspense/clear, /suspense/clear-batch, /suspense/director-receipt -> bank.suspense.clear; POST /bank/suspense/clears/{id}/approve|reject|reverse -> bank.suspense.approve; reads bank.view. Add suspense/clears and batches to the bank path-id resolver (393-397).
- Service checks: customer/director clears also need billing.post; reverse also needs accounting.reverse (enforced by reverse_entry).
- Payer aliases at /api/v1/billing/customers/{id}/payer-aliases: GET billing.view, POST/PATCH billing.manage.
- Role grants in 143: bank.suspense.clear -> roles holding bank.review; bank.suspense.approve -> roles holding bank.reconcile.
