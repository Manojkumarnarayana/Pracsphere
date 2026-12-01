BEGIN;

-- GSTR-2B import, purchase-register reconciliation and ITC review (PAM-027; PAM-GST-10 to PAM-GST-15, PAM-GST-18). Every statement is idempotent so the file can be applied twice.
-- Identifiers are at most 63 characters (checked by TT-PAM-004-01).
--
-- A GSTR-2B import and its rows are evidence: they are never edited. A reconciliation run and its rows are a record of what was found on a day: never edited either.
-- The only thing a person changes is an ITC decision, and that is an append-only table: a later decision supersedes an earlier one by time and the earlier row stays.

CREATE TABLE IF NOT EXISTS pam_gstr2b_imports (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    own_gstin varchar(15),
    return_period varchar(7),
    source_filename varchar(300) NOT NULL,
    source_format varchar(5) NOT NULL,
    file_sha256 varchar(64) NOT NULL,
    file_size integer NOT NULL,
    status varchar(10) NOT NULL,
    rejected_code varchar(40),
    rejected_reason text,
    row_count integer NOT NULL DEFAULT 0,
    totals_json jsonb NOT NULL DEFAULT '{}'::jsonb,
    sections_json jsonb NOT NULL DEFAULT '{}'::jsonb,
    warnings_json jsonb NOT NULL DEFAULT '[]'::jsonb,
    generated_on date,
    imported_by_user_id varchar(36) REFERENCES security_users(id),
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_pam_gstr2b_imports_format CHECK (source_format IN ('json', 'xlsx', 'unknown')),
    CONSTRAINT ck_pam_gstr2b_imports_status CHECK (status IN ('imported', 'rejected')),
    CONSTRAINT ck_pam_gstr2b_imports_reason CHECK (status = 'imported' OR rejected_reason IS NOT NULL)
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_pam_gstr2b_imports_file ON pam_gstr2b_imports (legal_entity_id, file_sha256) WHERE status = 'imported';
CREATE INDEX IF NOT EXISTS ix_pam_gstr2b_imports_scope ON pam_gstr2b_imports (organisation_id, legal_entity_id, return_period, created_at DESC);

CREATE TABLE IF NOT EXISTS pam_gstr2b_rows (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    import_id varchar(36) NOT NULL REFERENCES pam_gstr2b_imports(id),
    row_no integer NOT NULL,
    section varchar(8) NOT NULL,
    doc_type varchar(12) NOT NULL,
    supplier_gstin varchar(15) NOT NULL,
    supplier_name varchar(200),
    invoice_no varchar(80) NOT NULL,
    normalised_invoice_no varchar(80) NOT NULL,
    invoice_date date NOT NULL,
    invoice_value numeric(20,6) NOT NULL,
    taxable numeric(20,6) NOT NULL,
    igst numeric(20,6) NOT NULL DEFAULT 0,
    cgst numeric(20,6) NOT NULL DEFAULT 0,
    sgst numeric(20,6) NOT NULL DEFAULT 0,
    cess numeric(20,6) NOT NULL DEFAULT 0,
    place_of_supply varchar(2),
    reverse_charge boolean NOT NULL DEFAULT false,
    itc_available varchar(1),
    itc_reason text,
    supplier_period varchar(7),
    raw_json jsonb NOT NULL DEFAULT '{}'::jsonb,
    CONSTRAINT ck_pam_gstr2b_rows_section CHECK (section IN ('b2b', 'cdnr')),
    CONSTRAINT ck_pam_gstr2b_rows_doc_type CHECK (doc_type IN ('invoice', 'credit_note', 'debit_note')),
    CONSTRAINT ck_pam_gstr2b_rows_itc CHECK (itc_available IS NULL OR itc_available IN ('Y', 'N', 'T')),
    CONSTRAINT uq_pam_gstr2b_rows_no UNIQUE (import_id, row_no)
);
CREATE INDEX IF NOT EXISTS ix_pam_gstr2b_rows_key ON pam_gstr2b_rows (legal_entity_id, supplier_gstin, normalised_invoice_no);
CREATE INDEX IF NOT EXISTS ix_pam_gstr2b_rows_import ON pam_gstr2b_rows (import_id);

CREATE TABLE IF NOT EXISTS pam_gst_recon_runs (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    return_period varchar(7) NOT NULL,
    import_id varchar(36) NOT NULL REFERENCES pam_gstr2b_imports(id),
    status varchar(10) NOT NULL DEFAULT 'running',
    tolerance_json jsonb NOT NULL,
    books_from date NOT NULL,
    books_to date NOT NULL,
    rule_set_id varchar(36) REFERENCES gst_rule_sets(id),
    rule_set_version integer,
    rule_set_status varchar(10),
    summary_json jsonb NOT NULL DEFAULT '{}'::jsonb,
    prerequisite_json jsonb NOT NULL DEFAULT '{}'::jsonb,
    started_by_user_id varchar(36) REFERENCES security_users(id),
    created_at timestamptz NOT NULL DEFAULT now(),
    completed_at timestamptz,
    CONSTRAINT ck_pam_gst_recon_runs_status CHECK (status IN ('running', 'completed')),
    CONSTRAINT ck_pam_gst_recon_runs_dates CHECK (books_to >= books_from)
);
CREATE INDEX IF NOT EXISTS ix_pam_gst_recon_runs_scope ON pam_gst_recon_runs (organisation_id, legal_entity_id, return_period, created_at DESC);

CREATE TABLE IF NOT EXISTS pam_gst_recon_rows (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    run_id varchar(36) NOT NULL REFERENCES pam_gst_recon_runs(id),
    row_no integer NOT NULL,
    category varchar(16) NOT NULL,
    mode varchar(10),
    book_source varchar(14),
    voucher_id varchar(36) REFERENCES pam_vouchers(id),
    supplier_bill_id varchar(36) REFERENCES supplier_bills(id),
    document_id varchar(36) REFERENCES documents(id),
    gstr2b_row_id varchar(36) REFERENCES pam_gstr2b_rows(id),
    supplier_gstin varchar(15),
    supplier_name varchar(200),
    invoice_no varchar(80) NOT NULL,
    normalised_invoice_no varchar(80) NOT NULL,
    invoice_date date NOT NULL,
    doc_class varchar(8) NOT NULL DEFAULT 'invoice',
    book_json jsonb,
    gstr2b_json jsonb,
    diff_json jsonb NOT NULL DEFAULT '{}'::jsonb,
    explanation text NOT NULL,
    flags_json jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_pam_gst_recon_rows_category CHECK (category IN ('matched', 'value_mismatch', 'tax_mismatch', 'missing_in_2b', 'missing_in_books')),
    CONSTRAINT ck_pam_gst_recon_rows_mode CHECK (mode IS NULL OR mode IN ('exact', 'fuzzy', 'tolerance')),
    CONSTRAINT ck_pam_gst_recon_rows_source CHECK (book_source IS NULL OR book_source IN ('pam_voucher', 'supplier_bill')),
    CONSTRAINT ck_pam_gst_recon_rows_class CHECK (doc_class IN ('invoice', 'credit')),
    CONSTRAINT ck_pam_gst_recon_rows_sides CHECK ((category = 'missing_in_2b' AND book_json IS NOT NULL AND gstr2b_json IS NULL) OR (category = 'missing_in_books' AND gstr2b_json IS NOT NULL AND book_json IS NULL)
        OR (category IN ('matched', 'value_mismatch', 'tax_mismatch') AND book_json IS NOT NULL AND gstr2b_json IS NOT NULL)),
    CONSTRAINT uq_pam_gst_recon_rows_no UNIQUE (run_id, row_no)
);
CREATE INDEX IF NOT EXISTS ix_pam_gst_recon_rows_run ON pam_gst_recon_rows (run_id, category, row_no);
CREATE INDEX IF NOT EXISTS ix_pam_gst_recon_rows_key ON pam_gst_recon_rows (legal_entity_id, supplier_gstin, normalised_invoice_no);

-- The ITC decisions of a person (PAM-GST-13): accept, defer or reject, with a reason. Append-only; the effective decision of a row is the newest one. PracAutoMate records
-- the decision; it never claims the credit.
CREATE TABLE IF NOT EXISTS pam_itc_decisions (
    id varchar(36) PRIMARY KEY,
    seq bigint GENERATED ALWAYS AS IDENTITY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    run_id varchar(36) NOT NULL REFERENCES pam_gst_recon_runs(id),
    recon_row_id varchar(36) NOT NULL REFERENCES pam_gst_recon_rows(id),
    decision varchar(8) NOT NULL,
    reason text,
    supplier_gstin varchar(15),
    normalised_invoice_no varchar(80),
    doc_class varchar(8) NOT NULL DEFAULT 'invoice',
    source_key varchar(80) NOT NULL,
    itc_amount numeric(20,6),
    actor_user_id varchar(36) REFERENCES security_users(id),
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_pam_itc_decisions_decision CHECK (decision IN ('accept', 'defer', 'reject')),
    CONSTRAINT ck_pam_itc_decisions_reason CHECK (decision = 'accept' OR (reason IS NOT NULL AND length(btrim(reason)) >= 3))
);
CREATE INDEX IF NOT EXISTS ix_pam_itc_decisions_row ON pam_itc_decisions (recon_row_id, seq);
CREATE INDEX IF NOT EXISTS ix_pam_itc_decisions_key ON pam_itc_decisions (legal_entity_id, supplier_gstin, normalised_invoice_no, doc_class);

-- Evidence tables are append-only: no UPDATE, DELETE or TRUNCATE (reuses the function of migration 115).
DROP TRIGGER IF EXISTS trg_pam_gstr2b_imports_row ON pam_gstr2b_imports;
CREATE TRIGGER trg_pam_gstr2b_imports_row BEFORE UPDATE OR DELETE ON pam_gstr2b_imports FOR EACH ROW EXECUTE FUNCTION gst_append_only();
DROP TRIGGER IF EXISTS trg_pam_gstr2b_imports_trunc ON pam_gstr2b_imports;
CREATE TRIGGER trg_pam_gstr2b_imports_trunc BEFORE TRUNCATE ON pam_gstr2b_imports FOR EACH STATEMENT EXECUTE FUNCTION gst_append_only();
DROP TRIGGER IF EXISTS trg_pam_gstr2b_rows_row ON pam_gstr2b_rows;
CREATE TRIGGER trg_pam_gstr2b_rows_row BEFORE UPDATE OR DELETE ON pam_gstr2b_rows FOR EACH ROW EXECUTE FUNCTION gst_append_only();
DROP TRIGGER IF EXISTS trg_pam_gstr2b_rows_trunc ON pam_gstr2b_rows;
CREATE TRIGGER trg_pam_gstr2b_rows_trunc BEFORE TRUNCATE ON pam_gstr2b_rows FOR EACH STATEMENT EXECUTE FUNCTION gst_append_only();
DROP TRIGGER IF EXISTS trg_pam_gst_recon_rows_row ON pam_gst_recon_rows;
CREATE TRIGGER trg_pam_gst_recon_rows_row BEFORE UPDATE OR DELETE ON pam_gst_recon_rows FOR EACH ROW EXECUTE FUNCTION gst_append_only();
DROP TRIGGER IF EXISTS trg_pam_gst_recon_rows_trunc ON pam_gst_recon_rows;
CREATE TRIGGER trg_pam_gst_recon_rows_trunc BEFORE TRUNCATE ON pam_gst_recon_rows FOR EACH STATEMENT EXECUTE FUNCTION gst_append_only();
DROP TRIGGER IF EXISTS trg_pam_itc_decisions_row ON pam_itc_decisions;
CREATE TRIGGER trg_pam_itc_decisions_row BEFORE UPDATE OR DELETE ON pam_itc_decisions FOR EACH ROW EXECUTE FUNCTION gst_append_only();
DROP TRIGGER IF EXISTS trg_pam_itc_decisions_trunc ON pam_itc_decisions;
CREATE TRIGGER trg_pam_itc_decisions_trunc BEFORE TRUNCATE ON pam_itc_decisions FOR EACH STATEMENT EXECUTE FUNCTION gst_append_only();

-- A run may be completed once: the only update a run ever gets is status running -> completed with its summary and time.
CREATE OR REPLACE FUNCTION pam_gst_recon_runs_guard() RETURNS trigger AS $fn$
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'pam_gst_recon_runs is append-only (DELETE refused)' USING ERRCODE = '55000';
    END IF;
    IF OLD.status = 'completed' THEN
        RAISE EXCEPTION 'a completed GST reconciliation run is final' USING ERRCODE = '55000';
    END IF;
    IF NEW.id IS DISTINCT FROM OLD.id OR NEW.legal_entity_id IS DISTINCT FROM OLD.legal_entity_id OR NEW.return_period IS DISTINCT FROM OLD.return_period OR NEW.import_id IS DISTINCT FROM OLD.import_id
       OR NEW.tolerance_json IS DISTINCT FROM OLD.tolerance_json OR NEW.rule_set_id IS DISTINCT FROM OLD.rule_set_id THEN
        RAISE EXCEPTION 'a GST reconciliation run keeps its inputs' USING ERRCODE = '55000';
    END IF;
    RETURN NEW;
END;
$fn$ LANGUAGE plpgsql;
DROP TRIGGER IF EXISTS trg_pam_gst_recon_runs_guard ON pam_gst_recon_runs;
CREATE TRIGGER trg_pam_gst_recon_runs_guard BEFORE UPDATE OR DELETE ON pam_gst_recon_runs FOR EACH ROW EXECUTE FUNCTION pam_gst_recon_runs_guard();

COMMIT;
