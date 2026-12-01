BEGIN;

-- Purchase-side e-invoice and e-way bill checks (PAM-055; PAM-EIV-01 to PAM-EIV-12). Every statement is idempotent so the file can be applied twice.
-- Identifiers are at most 63 characters (checked by TT-PAM-004-01).
--
-- 1. The document's IRN as the duplicate rule reads it: a column pair on the document facts and a third duplicate kind, `irn`.
-- 2. What was read from a document's QR code (one row per reading; the decoded token, its header and payload, and the signature status at the time).
-- 3. Per supplier: does the company expect an e-invoice (an IRN) from this supplier? Turnover is unknown to PracAutoMate, so the person says.
-- 4. Public keys a person has recorded for checking the QR signature, each with the official source and the date it was obtained. None is shipped.
-- Nothing here calls the e-invoice portal or the e-way bill portal.

-- ------------------------------------------------------------------------------------------------------------------------------ 1. facts and duplicates
ALTER TABLE pam_document_facts ADD COLUMN IF NOT EXISTS irn_key varchar(64);
ALTER TABLE pam_document_facts ADD COLUMN IF NOT EXISTS irn_source varchar(8);
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM information_schema.table_constraints WHERE table_name = 'pam_document_facts' AND constraint_name = 'ck_pam_document_facts_irn') THEN
        ALTER TABLE pam_document_facts ADD CONSTRAINT ck_pam_document_facts_irn
            CHECK ((irn_key IS NULL AND irn_source IS NULL) OR (irn_key ~ '^[0-9a-f]{64}$' AND irn_source IN ('printed', 'qr')));
    END IF;
END $$;
CREATE INDEX IF NOT EXISTS ix_pam_document_facts_irn
    ON pam_document_facts (organisation_id, legal_entity_id, irn_key) WHERE irn_key IS NOT NULL;

-- A document that carries the IRN of an earlier document of the same company is a suspected duplicate of it (kind `irn`), flagged and never removed, like the other two kinds.
ALTER TABLE pam_document_meta DROP CONSTRAINT IF EXISTS ck_pam_document_meta_dup_kind;
ALTER TABLE pam_document_meta ADD CONSTRAINT ck_pam_document_meta_dup_kind CHECK (duplicate_kind IS NULL OR duplicate_kind IN ('exact', 'near', 'irn'));

-- ------------------------------------------------------------------------------------------------------------------------------ 2. the QR readings
CREATE TABLE IF NOT EXISTS pam_einvoice_scans (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    document_id varchar(36) NOT NULL REFERENCES documents(id),
    run_id varchar(36) REFERENCES pam_extraction_runs(id),
    status varchar(16) NOT NULL,
    reason text,
    method varchar(16),
    decoder varchar(60),
    pages_scanned integer NOT NULL DEFAULT 0,
    qr_count integer NOT NULL DEFAULT 0,
    other_qr_count integer NOT NULL DEFAULT 0,
    token text,
    token_sha256 varchar(64),
    header_json jsonb,
    payload_json jsonb,
    problems_json jsonb NOT NULL DEFAULT '[]'::jsonb,
    irn_key varchar(64),
    signature_status varchar(14) NOT NULL DEFAULT 'not_verified',
    signature_reason text,
    signature_key_id varchar(36),
    signature_checked_at timestamptz,
    signature_checked_by_user_id varchar(36) REFERENCES security_users(id),
    scanned_by_user_id varchar(36) REFERENCES security_users(id),
    scanned_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_pam_einvoice_scans_status CHECK (status IN ('decoded', 'no_qr', 'other_qr', 'unreadable', 'unavailable', 'failed', 'not_applicable')),
    CONSTRAINT ck_pam_einvoice_scans_signature CHECK (signature_status IN ('not_verified', 'verified', 'not_matching')),
    CONSTRAINT ck_pam_einvoice_scans_counts CHECK (pages_scanned >= 0 AND qr_count >= 0 AND other_qr_count >= 0),
    CONSTRAINT ck_pam_einvoice_scans_irn CHECK (irn_key IS NULL OR irn_key ~ '^[0-9a-f]{64}$'),
    CONSTRAINT ck_pam_einvoice_scans_decoded CHECK (status <> 'decoded' OR (token IS NOT NULL AND payload_json IS NOT NULL))
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_pam_einvoice_scans_run ON pam_einvoice_scans (run_id) WHERE run_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS ix_pam_einvoice_scans_document ON pam_einvoice_scans (organisation_id, legal_entity_id, document_id, scanned_at DESC, id DESC);
CREATE INDEX IF NOT EXISTS ix_pam_einvoice_scans_irn ON pam_einvoice_scans (organisation_id, legal_entity_id, irn_key) WHERE irn_key IS NOT NULL;

-- ------------------------------------------------------------------------------------------------------------------------------ 3. expectation per supplier
CREATE TABLE IF NOT EXISTS pam_einvoice_expectations (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    supplier_key varchar(80) NOT NULL,
    supplier_label varchar(200),
    expectation varchar(12) NOT NULL,
    reason varchar(300),
    set_by_user_id varchar(36) REFERENCES security_users(id),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_pam_einvoice_expectations_value CHECK (expectation IN ('expected', 'not_expected')),
    CONSTRAINT uq_pam_einvoice_expectations_supplier UNIQUE (organisation_id, legal_entity_id, supplier_key)
);
CREATE INDEX IF NOT EXISTS ix_pam_einvoice_expectations_list ON pam_einvoice_expectations (organisation_id, legal_entity_id, created_at DESC, id DESC);

-- ------------------------------------------------------------------------------------------------------------------------------ 4. recorded public keys
CREATE TABLE IF NOT EXISTS einvoice_trust_keys (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    name varchar(120) NOT NULL,
    environment varchar(10) NOT NULL,
    public_key_pem text NOT NULL,
    fingerprint_sha256 varchar(64) NOT NULL,
    key_bits integer NOT NULL,
    source_url varchar(300) NOT NULL,
    obtained_on date NOT NULL,
    note varchar(300),
    status varchar(10) NOT NULL DEFAULT 'active',
    created_by_user_id varchar(36) REFERENCES security_users(id),
    created_at timestamptz NOT NULL DEFAULT now(),
    withdrawn_by_user_id varchar(36) REFERENCES security_users(id),
    withdrawn_at timestamptz,
    withdraw_reason varchar(300),
    CONSTRAINT ck_einvoice_trust_keys_env CHECK (environment IN ('production', 'sandbox')),
    CONSTRAINT ck_einvoice_trust_keys_status CHECK (status IN ('active', 'withdrawn')),
    CONSTRAINT ck_einvoice_trust_keys_bits CHECK (key_bits >= 2048),
    CONSTRAINT ck_einvoice_trust_keys_source CHECK (source_url ~ '^https://'),
    CONSTRAINT uq_einvoice_trust_keys_fingerprint UNIQUE (organisation_id, fingerprint_sha256)
);
CREATE INDEX IF NOT EXISTS ix_einvoice_trust_keys_org ON einvoice_trust_keys (organisation_id, status, created_at DESC);

-- A recorded key is never edited and never deleted: it can only be withdrawn (and a withdrawn key stays withdrawn), so the history of what a signature was checked against is kept.
CREATE OR REPLACE FUNCTION einvoice_trust_keys_guard() RETURNS trigger AS $fn$
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'einvoice_trust_keys rows are never deleted (withdraw the key instead)' USING ERRCODE = '55000';
    END IF;
    IF NEW.id IS DISTINCT FROM OLD.id OR NEW.organisation_id IS DISTINCT FROM OLD.organisation_id OR NEW.name IS DISTINCT FROM OLD.name
       OR NEW.environment IS DISTINCT FROM OLD.environment OR NEW.public_key_pem IS DISTINCT FROM OLD.public_key_pem
       OR NEW.fingerprint_sha256 IS DISTINCT FROM OLD.fingerprint_sha256 OR NEW.key_bits IS DISTINCT FROM OLD.key_bits
       OR NEW.source_url IS DISTINCT FROM OLD.source_url OR NEW.obtained_on IS DISTINCT FROM OLD.obtained_on OR NEW.note IS DISTINCT FROM OLD.note
       OR NEW.created_by_user_id IS DISTINCT FROM OLD.created_by_user_id OR NEW.created_at IS DISTINCT FROM OLD.created_at THEN
        RAISE EXCEPTION 'a recorded public key cannot be edited: withdraw it and record another' USING ERRCODE = '55000';
    END IF;
    IF OLD.status = 'withdrawn' AND NEW.status IS DISTINCT FROM OLD.status THEN
        RAISE EXCEPTION 'a withdrawn public key stays withdrawn' USING ERRCODE = '55000';
    END IF;
    RETURN NEW;
END;
$fn$ LANGUAGE plpgsql;
DROP TRIGGER IF EXISTS trg_einvoice_trust_keys_guard ON einvoice_trust_keys;
CREATE TRIGGER trg_einvoice_trust_keys_guard BEFORE UPDATE OR DELETE ON einvoice_trust_keys FOR EACH ROW EXECUTE FUNCTION einvoice_trust_keys_guard();

COMMIT;
