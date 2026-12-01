BEGIN;

-- PracAutoMate approval-controlled posting (PAM-016; PAM-ACC-01 to PAM-ACC-14, PAM-VCH-12, PAM-API-06, decision D4). Every statement is idempotent so the
-- file can be applied twice. Identifiers are at most 63 characters (checked by TT-PAM-004-01).

-- ---------------------------------------------------------------------------------------------------------------
-- Voucher numbers (PAM-VCH-12): one counter per company, series and financial year, incremented with an upsert inside the posting transaction, so
-- numbers are gap-free (a rolled-back posting gives its number back) and concurrent postings queue on the row.
-- ---------------------------------------------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS pam_voucher_sequences (
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    series varchar(20) NOT NULL,
    financial_year varchar(9) NOT NULL,
    last_number integer NOT NULL DEFAULT 0 CHECK (last_number >= 0),
    PRIMARY KEY (legal_entity_id, series, financial_year)
);

-- ---------------------------------------------------------------------------------------------------------------
-- The posting log (PAM-ACC-04): per idempotency key, the SHA-256 fingerprint of the canonical lines and the journal it produced. The same key with
-- another fingerprint is refused before the engine is called.
-- ---------------------------------------------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS pam_posting_log (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    voucher_id varchar(36) NOT NULL REFERENCES pam_vouchers(id),
    revision integer NOT NULL,
    kind varchar(8) NOT NULL,
    idempotency_key varchar(180) NOT NULL,
    fingerprint varchar(64) NOT NULL,
    journal_id varchar(36) NOT NULL REFERENCES journals(id),
    actor_user_id varchar(36) REFERENCES security_users(id),
    client_key varchar(160),
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_pam_posting_log_kind CHECK (kind IN ('post', 'reverse')),
    CONSTRAINT uq_pam_posting_log_key UNIQUE (organisation_id, legal_entity_id, idempotency_key)
);
CREATE INDEX IF NOT EXISTS ix_pam_posting_log_voucher ON pam_posting_log (voucher_id, revision);

-- ---------------------------------------------------------------------------------------------------------------
-- The transactional outbox (ARC-6, spec/06 section 6): domain events are written in the same transaction as the change. It did not exist before
-- PAM-016; delivery is a later concern.
-- ---------------------------------------------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS outbox_events (
    id varchar(36) PRIMARY KEY,
    seq bigint GENERATED ALWAYS AS IDENTITY,
    organisation_id varchar(36) NOT NULL,
    legal_entity_id varchar(36),
    event_type varchar(80) NOT NULL,
    event_version integer NOT NULL DEFAULT 1,
    aggregate_type varchar(60) NOT NULL,
    aggregate_id varchar(120) NOT NULL,
    actor_type varchar(12) NOT NULL DEFAULT 'user',
    actor_id varchar(36),
    correlation_id varchar(80),
    causation_id varchar(36),
    payload_json jsonb NOT NULL DEFAULT '{}'::jsonb,
    occurred_at timestamptz NOT NULL DEFAULT now(),
    delivered_at timestamptz,
    attempts integer NOT NULL DEFAULT 0,
    CONSTRAINT ck_outbox_events_actor CHECK (actor_type IN ('user', 'service'))
);
CREATE INDEX IF NOT EXISTS ix_outbox_events_undelivered ON outbox_events (seq) WHERE delivered_at IS NULL;
CREATE INDEX IF NOT EXISTS ix_outbox_events_aggregate ON outbox_events (organisation_id, aggregate_type, aggregate_id, seq);

-- ---------------------------------------------------------------------------------------------------------------
-- Additive columns on the existing approval_requests (decision D2): the amount and currency the policy judged, the context (the voucher revision,
-- why a review was required), an expiry and the moment the approval was used. No existing column changes meaning.
-- ---------------------------------------------------------------------------------------------------------------
ALTER TABLE approval_requests ADD COLUMN IF NOT EXISTS amount numeric(20,6);
ALTER TABLE approval_requests ADD COLUMN IF NOT EXISTS currency varchar(3);
ALTER TABLE approval_requests ADD COLUMN IF NOT EXISTS context_json jsonb NOT NULL DEFAULT '{}'::jsonb;
ALTER TABLE approval_requests ADD COLUMN IF NOT EXISTS expires_at timestamptz;
ALTER TABLE approval_requests ADD COLUMN IF NOT EXISTS consumed_at timestamptz;
ALTER TABLE approval_requests ADD COLUMN IF NOT EXISTS consumed_by_user_id varchar(36) REFERENCES security_users(id);
CREATE INDEX IF NOT EXISTS ix_approval_requests_resource ON approval_requests (resource_type, resource_id);

-- ---------------------------------------------------------------------------------------------------------------
-- The catalogue permission that lets a user post into a soft-locked period (spec/05 section 3). Seeded here so it can be granted; nothing is granted.
-- ---------------------------------------------------------------------------------------------------------------
INSERT INTO security_permissions (id, code, name) VALUES
    (gen_random_uuid()::text, 'accounting.post_soft_locked', 'Post into a soft-locked accounting period')
ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;

COMMIT;
