BEGIN;

-- PracAutoMate accounting exception handling (PAM-017; PAM-VCH-15, PAM-VCH-16, PAM-BKP-09). Every statement is idempotent so the file can be applied
-- twice. Identifiers are at most 63 characters (checked by TT-PAM-004-01). Additive only: the table was created by migration 096 for dead-lettered jobs.

-- What kind of exception it is, and what it points at: the voucher, the document it came from, and the field or line concerned.
ALTER TABLE pam_exceptions ADD COLUMN IF NOT EXISTS kind varchar(20) NOT NULL DEFAULT 'job';
ALTER TABLE pam_exceptions ADD COLUMN IF NOT EXISTS voucher_id varchar(36) REFERENCES pam_vouchers(id);
ALTER TABLE pam_exceptions ADD COLUMN IF NOT EXISTS document_id varchar(36) REFERENCES documents(id);
ALTER TABLE pam_exceptions ADD COLUMN IF NOT EXISTS field_name varchar(80);

-- How it was closed: who said what (resolved_at and resolved_by_user_id already exist), and how many times a retry was asked for.
ALTER TABLE pam_exceptions ADD COLUMN IF NOT EXISTS resolution_kind varchar(20);
ALTER TABLE pam_exceptions ADD COLUMN IF NOT EXISTS resolution_reason text;
ALTER TABLE pam_exceptions ADD COLUMN IF NOT EXISTS retry_count integer NOT NULL DEFAULT 0;
ALTER TABLE pam_exceptions ADD COLUMN IF NOT EXISTS last_retried_at timestamptz;
ALTER TABLE pam_exceptions ADD COLUMN IF NOT EXISTS updated_at timestamptz NOT NULL DEFAULT now();

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM information_schema.table_constraints WHERE table_name = 'pam_exceptions' AND constraint_name = 'ck_pam_exceptions_kind') THEN
        ALTER TABLE pam_exceptions ADD CONSTRAINT ck_pam_exceptions_kind CHECK (kind IN ('job', 'validation', 'mapping', 'posting'));
    END IF;
    IF NOT EXISTS (SELECT 1 FROM information_schema.table_constraints WHERE table_name = 'pam_exceptions' AND constraint_name = 'ck_pam_exceptions_resolution_kind') THEN
        ALTER TABLE pam_exceptions ADD CONSTRAINT ck_pam_exceptions_resolution_kind
            CHECK (resolution_kind IS NULL OR resolution_kind IN ('manual', 'dismissed', 'auto', 'retried', 'mapped', 'cancelled'));
    END IF;
END $$;

-- Rows written by PAM-016 before these columns existed: a posting failure on a voucher.
UPDATE pam_exceptions
   SET kind = 'posting', voucher_id = source_id, document_id = NULLIF(detail_json ->> 'document_id', '')
 WHERE source_type = 'voucher' AND code = 'posting_failed' AND kind = 'job';

CREATE INDEX IF NOT EXISTS ix_pam_exceptions_kind ON pam_exceptions (organisation_id, legal_entity_id, kind, status, created_at DESC);
CREATE INDEX IF NOT EXISTS ix_pam_exceptions_voucher ON pam_exceptions (voucher_id, status) WHERE voucher_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS ix_pam_exceptions_document ON pam_exceptions (document_id) WHERE document_id IS NOT NULL;

COMMIT;
