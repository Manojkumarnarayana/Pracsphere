BEGIN;

ALTER TABLE staging_rows
    DROP CONSTRAINT IF EXISTS staging_rows_connector_profile_id_source_fingerprint_key;

CREATE INDEX IF NOT EXISTS ix_staging_rows_connector_fingerprint
    ON staging_rows(connector_profile_id, source_fingerprint);

COMMIT;
