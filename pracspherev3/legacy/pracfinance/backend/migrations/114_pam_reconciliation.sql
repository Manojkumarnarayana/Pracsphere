BEGIN;

-- PracAutoMate reconciliation workbench and the bank reconciliation fix (PAM-025; PAM-BNK-10, PAM-REC-01 to PAM-REC-07, GAP-BNK-01, GAP-BNK-02).
-- Every statement is idempotent so the file can be applied twice. Identifiers are at most 63 characters (checked by TT-PAM-004-01).
--
-- Two parts. First, inside `bank` (decision D10, smallest compatible change): the lines of a reconciliation, so a completed reconciliation says which bank
-- lines it included and which ledger line each was matched to, and a ledger line can be matched to one bank line only. Second, the workbench: sessions, the
-- candidate and confirmed matches of a session, and an append-only history of every decision.

-- ---------------------------------------------------------------------------------------------------------------
-- bank: what a reconciliation included (APP-03 `bank_reconciliation_lines`) and the extra facts a completed one records
-- ---------------------------------------------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS bank_reconciliation_lines (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    reconciliation_id varchar(36) NOT NULL REFERENCES bank_reconciliations(id),
    bank_transaction_id varchar(36) NOT NULL REFERENCES bank_transactions(id),
    journal_line_id varchar(36) NOT NULL REFERENCES journal_lines(id),
    amount numeric(20,6) NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_bank_recon_lines_txn UNIQUE (reconciliation_id, bank_transaction_id)
);
CREATE INDEX IF NOT EXISTS ix_bank_recon_lines_recon ON bank_reconciliation_lines (reconciliation_id);
CREATE INDEX IF NOT EXISTS ix_bank_recon_lines_txn ON bank_reconciliation_lines (bank_transaction_id);

ALTER TABLE bank_reconciliations ADD COLUMN IF NOT EXISTS unmatched_bank_total numeric(20,6);
ALTER TABLE bank_reconciliations ADD COLUMN IF NOT EXISTS unmatched_ledger_total numeric(20,6);
ALTER TABLE bank_reconciliations ADD COLUMN IF NOT EXISTS completed_by_user_id varchar(36) REFERENCES security_users(id);
ALTER TABLE bank_reconciliations ADD COLUMN IF NOT EXISTS reopened_at timestamptz;
ALTER TABLE bank_reconciliations ADD COLUMN IF NOT EXISTS reopened_by_user_id varchar(36) REFERENCES security_users(id);
ALTER TABLE bank_reconciliations ADD COLUMN IF NOT EXISTS reopen_reason text;

-- A ledger line is matched to at most one bank line (GAP-BNK-02): the second attempt is refused by the database, whoever makes it.
CREATE UNIQUE INDEX IF NOT EXISTS uq_bank_txn_journal_line ON bank_transactions (matched_source_id) WHERE matched_source_type = 'journal_line';

INSERT INTO security_permissions (id, code, name) VALUES
    (gen_random_uuid()::text, 'bank.unreconcile', 'Reopen a completed bank reconciliation')
ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;

-- ---------------------------------------------------------------------------------------------------------------
-- The workbench (PAM-REC-01 to PAM-REC-07). One session compares one kind of records over a period.
-- ---------------------------------------------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS pam_recon_sessions (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    recon_type varchar(16) NOT NULL,
    title varchar(200) NOT NULL,
    bank_account_id varchar(36) REFERENCES bank_accounts(id),
    period_start date NOT NULL,
    period_end date NOT NULL,
    statement_balance numeric(20,6),
    status varchar(12) NOT NULL DEFAULT 'open',
    amount_tolerance numeric(20,6) NOT NULL DEFAULT 0,
    date_window_days integer NOT NULL DEFAULT 3,
    bank_reconciliation_id varchar(36) REFERENCES bank_reconciliations(id),
    summary_json jsonb NOT NULL DEFAULT '{}'::jsonb,
    last_run_at timestamptz,
    created_by_user_id varchar(36) REFERENCES security_users(id),
    created_at timestamptz NOT NULL DEFAULT now(),
    completed_at timestamptz,
    CONSTRAINT ck_pam_recon_sessions_type CHECK (recon_type IN ('bank', 'invoice_payment', 'documents', 'gstr2b', 'tally')),
    CONSTRAINT ck_pam_recon_sessions_status CHECK (status IN ('open', 'completed')),
    CONSTRAINT ck_pam_recon_sessions_period CHECK (period_end >= period_start),
    CONSTRAINT ck_pam_recon_sessions_tolerance CHECK (amount_tolerance >= 0 AND date_window_days >= 0)
);
CREATE INDEX IF NOT EXISTS ix_pam_recon_sessions_scope ON pam_recon_sessions (organisation_id, legal_entity_id, recon_type, created_at DESC);

-- One row is one candidate or confirmed match: the left records (bank lines), the right records (journal lines, invoices or bills) with the amount of each,
-- how it was found, and the evidence. A confirmed or rejected match keeps its row; an unmatch sets `unmatched`.
CREATE TABLE IF NOT EXISTS pam_recon_matches (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    session_id varchar(36) NOT NULL REFERENCES pam_recon_sessions(id),
    left_type varchar(16) NOT NULL,
    left_ids jsonb NOT NULL,
    left_amount numeric(20,6) NOT NULL,
    right_type varchar(16) NOT NULL,
    rights_json jsonb NOT NULL,
    right_amount numeric(20,6) NOT NULL,
    difference numeric(20,6) NOT NULL DEFAULT 0,
    mode varchar(12) NOT NULL,
    score numeric(4,3) NOT NULL,
    evidence_json jsonb NOT NULL,
    status varchar(12) NOT NULL DEFAULT 'suggested',
    decided_by_user_id varchar(36) REFERENCES security_users(id),
    decided_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_pam_recon_matches_mode CHECK (mode IN ('exact', 'rule', 'tolerance', 'suggested', 'manual')),
    CONSTRAINT ck_pam_recon_matches_status CHECK (status IN ('suggested', 'confirmed', 'rejected', 'unmatched', 'superseded')),
    CONSTRAINT ck_pam_recon_matches_score CHECK (score >= 0 AND score <= 1),
    CONSTRAINT ck_pam_recon_matches_evidence CHECK (jsonb_typeof(evidence_json) = 'array' AND jsonb_array_length(evidence_json) >= 1),
    CONSTRAINT ck_pam_recon_matches_sides CHECK (jsonb_typeof(left_ids) = 'array' AND jsonb_array_length(left_ids) >= 1 AND jsonb_typeof(rights_json) = 'array' AND jsonb_array_length(rights_json) >= 1)
);
CREATE INDEX IF NOT EXISTS ix_pam_recon_matches_session ON pam_recon_matches (session_id, status);

-- Every confirm, unmatch, rejection, manual match, ignore and completion, append-only: a trigger refuses UPDATE, DELETE and TRUNCATE (PAM-REC-04).
CREATE TABLE IF NOT EXISTS pam_recon_decisions (
    id varchar(36) PRIMARY KEY,
    seq bigint GENERATED ALWAYS AS IDENTITY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    session_id varchar(36) NOT NULL REFERENCES pam_recon_sessions(id),
    match_id varchar(36) REFERENCES pam_recon_matches(id),
    action varchar(16) NOT NULL,
    actor_user_id varchar(36) REFERENCES security_users(id),
    reason text,
    detail_json jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_pam_recon_decisions_action CHECK (action IN ('confirm', 'reject', 'unmatch', 'manual_match', 'ignore', 'restore', 'complete', 'reopen'))
);
CREATE INDEX IF NOT EXISTS ix_pam_recon_decisions_session ON pam_recon_decisions (session_id, seq);

CREATE OR REPLACE FUNCTION pam_recon_decisions_append_only() RETURNS trigger AS $fn$
BEGIN
    RAISE EXCEPTION 'pam_recon_decisions is append-only (% refused)', TG_OP USING ERRCODE = '55000';
END;
$fn$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_pam_recon_decisions_row ON pam_recon_decisions;
CREATE TRIGGER trg_pam_recon_decisions_row BEFORE UPDATE OR DELETE ON pam_recon_decisions
    FOR EACH ROW EXECUTE FUNCTION pam_recon_decisions_append_only();
DROP TRIGGER IF EXISTS trg_pam_recon_decisions_truncate ON pam_recon_decisions;
CREATE TRIGGER trg_pam_recon_decisions_truncate BEFORE TRUNCATE ON pam_recon_decisions
    FOR EACH STATEMENT EXECUTE FUNCTION pam_recon_decisions_append_only();

COMMIT;
