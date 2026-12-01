BEGIN;

-- PracAutoMate bank statement ingestion (PAM-023; PAM-BNK-01 to PAM-BNK-06, PAM-BNK-11). Every statement is idempotent so the file can be applied twice.
-- Identifiers are at most 63 characters (checked by TT-PAM-004-01). Statements and their lines stay in `bank_statements` and `bank_transactions`
-- (decision D10): nothing here is a second statement table, only the company's column profiles, a record of each import, and what is known about
-- how well each line was read.

-- ---------------------------------------------------------------------------------------------------------------
-- Column profiles: how one bank lays out its CSV or XLSX statement (PAM-BNK-02). Data, not code; switched off, never deleted.
-- ---------------------------------------------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS pam_bank_profiles (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    name varchar(120) NOT NULL,
    bank_name varchar(160),
    profile_json jsonb NOT NULL,
    active boolean NOT NULL DEFAULT true,
    created_by_user_id varchar(36) REFERENCES security_users(id),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_pam_bank_profiles_name CHECK (length(btrim(name)) >= 1)
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_pam_bank_profiles_name ON pam_bank_profiles (organisation_id, legal_entity_id, lower(name)) WHERE active;

-- ---------------------------------------------------------------------------------------------------------------
-- One row per import of a statement file: which file, which profile, what the checks found, and who accepted a balance gap and why.
-- ---------------------------------------------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS pam_bank_imports (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    bank_account_id varchar(36) NOT NULL REFERENCES bank_accounts(id),
    statement_id varchar(36) REFERENCES bank_statements(id),
    document_id varchar(36) REFERENCES documents(id),
    profile_id varchar(36) REFERENCES pam_bank_profiles(id),
    source_kind varchar(8) NOT NULL,
    engine varchar(20) NOT NULL,
    status varchar(12) NOT NULL,
    lines_total integer NOT NULL DEFAULT 0,
    lines_inserted integer NOT NULL DEFAULT 0,
    lines_duplicate integer NOT NULL DEFAULT 0,
    lines_flagged integer NOT NULL DEFAULT 0,
    opening_balance numeric(20,6),
    closing_balance numeric(20,6),
    balance_ok boolean NOT NULL DEFAULT true,
    balance_accepted_reason text,
    continuity_json jsonb NOT NULL DEFAULT '{}'::jsonb,
    issues_json jsonb NOT NULL DEFAULT '[]'::jsonb,
    imported_by_user_id varchar(36) REFERENCES security_users(id),
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_pam_bank_imports_kind CHECK (source_kind IN ('csv', 'xlsx', 'pdf')),
    CONSTRAINT ck_pam_bank_imports_status CHECK (status IN ('imported', 'duplicate', 'nothing_new'))
);
CREATE INDEX IF NOT EXISTS ix_pam_bank_imports_scope ON pam_bank_imports (organisation_id, legal_entity_id, bank_account_id, created_at DESC);
CREATE INDEX IF NOT EXISTS ix_pam_bank_imports_document ON pam_bank_imports (document_id) WHERE document_id IS NOT NULL;

-- ---------------------------------------------------------------------------------------------------------------
-- What is known about one line beyond what `bank_transactions` holds: the row of the file it came from, how confidently it was read, and whether a
-- person must check it before it is classified (PAM-BNK-03). A line without a row here was read from a spreadsheet and is fully trusted.
-- ---------------------------------------------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS pam_bank_line_meta (
    bank_transaction_id varchar(36) PRIMARY KEY REFERENCES bank_transactions(id),
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    import_id varchar(36) NOT NULL REFERENCES pam_bank_imports(id),
    source_row integer,
    confidence numeric(4,3) NOT NULL DEFAULT 1,
    needs_review boolean NOT NULL DEFAULT false,
    review_reason text,
    reviewed_by_user_id varchar(36) REFERENCES security_users(id),
    reviewed_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_pam_bank_line_meta_conf CHECK (confidence >= 0 AND confidence <= 1)
);
CREATE INDEX IF NOT EXISTS ix_pam_bank_line_meta_import ON pam_bank_line_meta (import_id);
CREATE INDEX IF NOT EXISTS ix_pam_bank_line_meta_review ON pam_bank_line_meta (organisation_id, legal_entity_id) WHERE needs_review;

COMMIT;
