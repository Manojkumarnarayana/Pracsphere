BEGIN;

-- PracAutoMate document management (PAM-006, PAM-007, PAM-011; decisions D2, D8). Every statement is idempotent so the file can
-- be applied twice. Identifiers are at most 63 characters (checked by TT-PAM-004-01).

-- ---------------------------------------------------------------------------------------------------------------
-- Duplicate review state on the PAM document metadata (PAM-DOC-09, PAM-DOC-10)
-- ---------------------------------------------------------------------------------------------------------------
ALTER TABLE pam_document_meta ADD COLUMN IF NOT EXISTS duplicate_kind varchar(8);
ALTER TABLE pam_document_meta ADD COLUMN IF NOT EXISTS duplicate_reviewed_by_user_id varchar(36) REFERENCES security_users(id);
ALTER TABLE pam_document_meta ADD COLUMN IF NOT EXISTS duplicate_reviewed_at timestamptz;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM information_schema.table_constraints WHERE table_name = 'pam_document_meta' AND constraint_name = 'ck_pam_document_meta_dup_kind') THEN
        ALTER TABLE pam_document_meta ADD CONSTRAINT ck_pam_document_meta_dup_kind
            CHECK (duplicate_kind IS NULL OR duplicate_kind IN ('exact', 'near'));
    END IF;
    IF NOT EXISTS (SELECT 1 FROM information_schema.table_constraints WHERE table_name = 'pam_document_meta' AND constraint_name = 'ck_pam_document_meta_dup_consistent') THEN
        ALTER TABLE pam_document_meta ADD CONSTRAINT ck_pam_document_meta_dup_consistent
            CHECK (duplicate_status IS NULL OR (duplicate_of_id IS NOT NULL AND duplicate_kind IS NOT NULL));
    END IF;
    IF NOT EXISTS (SELECT 1 FROM information_schema.table_constraints WHERE table_name = 'pam_document_meta' AND constraint_name = 'ck_pam_document_meta_category') THEN
        ALTER TABLE pam_document_meta ADD CONSTRAINT ck_pam_document_meta_category
            CHECK (category IS NULL OR category IN (
                'purchase_invoice', 'sales_invoice', 'credit_note', 'debit_note', 'receipt',
                'payment_voucher', 'bank_statement', 'expense_bill', 'journal_support'));
    END IF;
    IF NOT EXISTS (SELECT 1 FROM information_schema.table_constraints WHERE table_name = 'documents' AND constraint_name = 'ck_documents_retention_class') THEN
        ALTER TABLE documents ADD CONSTRAINT ck_documents_retention_class
            CHECK (retention_class IN ('statutory', 'gst_records'));
    END IF;
END
$$;

-- A version number is never reused inside one logical document, even by two requests racing (PAM-DOC-08).
CREATE UNIQUE INDEX IF NOT EXISTS uq_pam_document_meta_logical_version
    ON pam_document_meta (logical_document_id, version_no) WHERE logical_document_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS ix_pam_document_meta_duplicate
    ON pam_document_meta (organisation_id, legal_entity_id, duplicate_status) WHERE duplicate_status IS NOT NULL;
CREATE INDEX IF NOT EXISTS ix_pam_document_meta_category
    ON pam_document_meta (organisation_id, legal_entity_id, financial_year, category);

-- ---------------------------------------------------------------------------------------------------------------
-- Searchable facts about a document: entered by a person now, supplied by extraction in Part 05 (PAM-DOC-10, PAM-DOC-12)
-- ---------------------------------------------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS pam_document_facts (
    document_id varchar(36) PRIMARY KEY REFERENCES documents(id),
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    supplier_name varchar(200),
    invoice_number varchar(80),
    document_date date,
    amount numeric(18, 2),
    supplier_key varchar(200),
    invoice_key varchar(80),
    source varchar(12) NOT NULL DEFAULT 'manual',
    updated_by_user_id varchar(36) REFERENCES security_users(id),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_pam_document_facts_source CHECK (source IN ('manual', 'extraction'))
);
CREATE INDEX IF NOT EXISTS ix_pam_document_facts_near
    ON pam_document_facts (organisation_id, legal_entity_id, invoice_key, document_date, amount)
    WHERE supplier_key IS NOT NULL AND invoice_key IS NOT NULL AND document_date IS NOT NULL AND amount IS NOT NULL;
CREATE INDEX IF NOT EXISTS ix_pam_document_facts_supplier
    ON pam_document_facts (organisation_id, legal_entity_id, supplier_key);

-- ---------------------------------------------------------------------------------------------------------------
-- Append-only document history (PAM-DOC-14). A trigger refuses UPDATE, DELETE and TRUNCATE, so no code path can edit it.
-- ---------------------------------------------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS pam_document_events (
    id varchar(36) PRIMARY KEY,
    seq bigint GENERATED ALWAYS AS IDENTITY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    document_id varchar(36) NOT NULL REFERENCES documents(id),
    logical_document_id varchar(36),
    event_type varchar(40) NOT NULL,
    actor_user_id varchar(36) REFERENCES security_users(id),
    detail_json jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_pam_document_events_type CHECK (event_type IN (
        'uploaded', 'version_added', 'scan_result', 'duplicate_flagged', 'duplicate_dismissed', 'duplicate_confirmed',
        'metadata_updated', 'retention_updated', 'downloaded', 'previewed', 'extraction', 'deleted'))
);
CREATE INDEX IF NOT EXISTS ix_pam_document_events_document ON pam_document_events (document_id, seq);
CREATE INDEX IF NOT EXISTS ix_pam_document_events_logical ON pam_document_events (logical_document_id, seq) WHERE logical_document_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS ix_pam_document_events_scope ON pam_document_events (organisation_id, legal_entity_id, created_at DESC);

CREATE OR REPLACE FUNCTION pam_document_events_append_only() RETURNS trigger AS $fn$
BEGIN
    RAISE EXCEPTION 'pam_document_events is append-only (% refused)', TG_OP USING ERRCODE = '55000';
END;
$fn$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_pam_document_events_row ON pam_document_events;
CREATE TRIGGER trg_pam_document_events_row BEFORE UPDATE OR DELETE ON pam_document_events
    FOR EACH ROW EXECUTE FUNCTION pam_document_events_append_only();
DROP TRIGGER IF EXISTS trg_pam_document_events_truncate ON pam_document_events;
CREATE TRIGGER trg_pam_document_events_truncate BEFORE TRUNCATE ON pam_document_events
    FOR EACH STATEMENT EXECUTE FUNCTION pam_document_events_append_only();

COMMIT;
