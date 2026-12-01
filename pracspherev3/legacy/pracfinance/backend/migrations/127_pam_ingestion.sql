BEGIN;

-- PracAutoMate ingestion channels (PAM-047; GAP-PAM-30, DEF-2; decisions in PAM-000-DECISIONS "PAM-047"). Every statement is idempotent so the file can be applied twice.
-- Identifiers are at most 63 characters (checked by TT-PAM-004-01).
--
-- connector_profiles.connector_type   two more kinds of connection: 'email' (an IMAP mailbox) and 'storage' (an S3-compatible bucket, or a folder on the server). The CHECK of migration 015
--                                     is replaced by one that lists them; no existing row changes.
-- pam_ingest_runs                     one poll of one connection: who started it (a person, or the schedule), what it saw, stored, skipped, rejected and what failed. At most one run per
--                                     connection is 'running' (a partial unique index), so two workers cannot read the same mailbox at once.
-- pam_ingest_items                    what a poll did with each message, object or file, one row per file (part_name <> '') and one row per message (part_name = ''). It is how a message
--                                     or file that was already taken is recognised the next time (by message id or key and content hash), and how a person sees why something was not.

DO $$
DECLARE
    old_check text;
BEGIN
    -- the CHECK of migration 015 was created without a name (the database chose one): find it by what it says and drop it, then add the wider one once
    FOR old_check IN
        SELECT c.conname FROM pg_catalog."pg_constraint" c
        WHERE c.conrelid = 'connector_profiles'::regclass AND c.contype = 'c' AND pg_get_constraintdef(c.oid) LIKE '%connector_type%' AND c.conname <> 'ck_connector_profiles_type'
    LOOP
        EXECUTE format('ALTER TABLE connector_profiles DROP CONSTRAINT %I', old_check);
    END LOOP;
    IF NOT EXISTS (SELECT 1 FROM information_schema.table_constraints WHERE table_name = 'connector_profiles' AND constraint_name = 'ck_connector_profiles_type') THEN
        ALTER TABLE connector_profiles ADD CONSTRAINT ck_connector_profiles_type CHECK (connector_type IN ('file', 'api', 'tally', 'webhook', 'email', 'storage'));
    END IF;
END $$;

CREATE TABLE IF NOT EXISTS pam_ingest_runs (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    connector_id varchar(36) NOT NULL REFERENCES connector_profiles(id),
    channel varchar(12) NOT NULL,
    run_trigger varchar(10) NOT NULL,
    status varchar(12) NOT NULL DEFAULT 'running',
    reason text,
    actor_user_id varchar(36) REFERENCES security_users(id),
    started_at timestamptz NOT NULL DEFAULT now(),
    finished_at timestamptz,
    seen_count integer NOT NULL DEFAULT 0,
    stored_count integer NOT NULL DEFAULT 0,
    duplicate_count integer NOT NULL DEFAULT 0,
    skipped_count integer NOT NULL DEFAULT 0,
    rejected_count integer NOT NULL DEFAULT 0,
    failed_count integer NOT NULL DEFAULT 0,
    details_json jsonb NOT NULL DEFAULT '{}'::jsonb,
    CONSTRAINT ck_pam_ingest_runs_channel CHECK (channel IN ('email', 's3', 'folder')),
    CONSTRAINT ck_pam_ingest_runs_trigger CHECK (run_trigger IN ('manual', 'scheduled')),
    CONSTRAINT ck_pam_ingest_runs_status CHECK (status IN ('running', 'succeeded', 'partial', 'failed', 'unavailable')),
    CONSTRAINT ck_pam_ingest_runs_counts CHECK (seen_count >= 0 AND stored_count >= 0 AND duplicate_count >= 0 AND skipped_count >= 0 AND rejected_count >= 0 AND failed_count >= 0)
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_pam_ingest_runs_running ON pam_ingest_runs (connector_id) WHERE status = 'running';
CREATE INDEX IF NOT EXISTS ix_pam_ingest_runs_connector ON pam_ingest_runs (connector_id, started_at DESC);
CREATE INDEX IF NOT EXISTS ix_pam_ingest_runs_scope ON pam_ingest_runs (organisation_id, legal_entity_id, started_at DESC);

CREATE TABLE IF NOT EXISTS pam_ingest_items (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    connector_id varchar(36) NOT NULL REFERENCES connector_profiles(id),
    run_id varchar(36) NOT NULL REFERENCES pam_ingest_runs(id),
    channel varchar(12) NOT NULL,
    source_ref varchar(500) NOT NULL,
    source_version varchar(200) NOT NULL DEFAULT '',
    part_name varchar(255) NOT NULL DEFAULT '',
    part_sha256 varchar(64),
    sender varchar(320),
    subject varchar(300),
    status varchar(16) NOT NULL,
    reason text,
    document_id varchar(36) REFERENCES documents(id),
    size_bytes bigint,
    detail_json jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_pam_ingest_items_channel CHECK (channel IN ('email', 's3', 'folder')),
    CONSTRAINT ck_pam_ingest_items_status CHECK (status IN ('stored', 'rejected', 'skipped_sender', 'skipped_auth', 'skipped_type', 'no_attachment', 'done', 'failed'))
);
-- a file (a part) of a message or an object is taken once: the same name and the same content from the same message id or key is the same file
CREATE UNIQUE INDEX IF NOT EXISTS uq_pam_ingest_items_part ON pam_ingest_items (connector_id, source_ref, part_name, (COALESCE(part_sha256, ''))) WHERE part_name <> '' AND status <> 'failed';
-- a message, object or file as a whole is concluded once per version (the size of a message, the ETag of an object, the size and time of a file)
CREATE UNIQUE INDEX IF NOT EXISTS uq_pam_ingest_items_message ON pam_ingest_items (connector_id, source_ref, source_version) WHERE part_name = '' AND status <> 'failed';
CREATE INDEX IF NOT EXISTS ix_pam_ingest_items_connector ON pam_ingest_items (connector_id, created_at DESC);
CREATE INDEX IF NOT EXISTS ix_pam_ingest_items_run ON pam_ingest_items (run_id);
CREATE INDEX IF NOT EXISTS ix_pam_ingest_items_document ON pam_ingest_items (document_id) WHERE document_id IS NOT NULL;

COMMIT;
