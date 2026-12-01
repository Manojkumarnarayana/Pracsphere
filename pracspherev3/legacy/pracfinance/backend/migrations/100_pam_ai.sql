BEGIN;

-- PracAutoMate AI extraction (PAM-009; decision D6.7). Every statement is idempotent so the file can be applied twice.
-- Identifiers are at most 63 characters (checked by TT-PAM-004-01).

-- What the run decided about AI, and the checks (arithmetic, GSTIN, tax type, dates, gaps) that were open when it finished.
ALTER TABLE pam_extraction_runs ADD COLUMN IF NOT EXISTS ai_status varchar(16);
ALTER TABLE pam_extraction_runs ADD COLUMN IF NOT EXISTS ai_note text;
ALTER TABLE pam_extraction_runs ADD COLUMN IF NOT EXISTS validation_json jsonb NOT NULL DEFAULT '[]'::jsonb;

-- ---------------------------------------------------------------------------------------------------------------
-- The price book: effective-dated prices per million tokens. It ships EMPTY on purpose: this project cannot verify a provider's
-- current prices, and a cost computed from a guess would look like a fact. A call with no price in force is logged with a
-- NULL cost ("not priced"), never zero.
-- ---------------------------------------------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS pam_ai_price_book (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) REFERENCES legal_entities(id),
    provider varchar(30) NOT NULL,
    model varchar(120) NOT NULL,
    effective_from date NOT NULL,
    effective_to date,
    input_per_million numeric(18, 6) NOT NULL,
    output_per_million numeric(18, 6) NOT NULL,
    currency varchar(3) NOT NULL,
    source_reference text,
    created_by_user_id varchar(36) REFERENCES security_users(id),
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_pam_ai_price_book_prices CHECK (input_per_million >= 0 AND output_per_million >= 0),
    CONSTRAINT ck_pam_ai_price_book_range CHECK (effective_to IS NULL OR effective_to >= effective_from)
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_pam_ai_price_book_start
    ON pam_ai_price_book (organisation_id, COALESCE(legal_entity_id, ''), provider, model, effective_from);

-- ---------------------------------------------------------------------------------------------------------------
-- One row per call to a model (PAM-AIP-04): who asked about which document, provider, model, tokens, cost from the price book
-- on the day of the call, latency, outcome and the SHA-256 of what was sent and received. The bodies are NULL unless
-- PRACFINANCE_AI_LOG_PAYLOADS is true. A call that was never made (AI off, no key) has no row.
-- ---------------------------------------------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS pam_ai_calls (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    document_id varchar(36) REFERENCES documents(id),
    run_id varchar(36) REFERENCES pam_extraction_runs(id),
    purpose varchar(30) NOT NULL DEFAULT 'extraction',
    provider varchar(30) NOT NULL,
    model varchar(120) NOT NULL,
    status varchar(12) NOT NULL,
    input_tokens integer NOT NULL DEFAULT 0,
    output_tokens integer NOT NULL DEFAULT 0,
    cost_amount numeric(18, 6),
    cost_currency varchar(3),
    price_id varchar(36) REFERENCES pam_ai_price_book(id),
    latency_ms integer NOT NULL DEFAULT 0,
    attempts integer NOT NULL DEFAULT 1,
    prompt_sha256 varchar(64),
    response_sha256 varchar(64),
    prompt_body text,
    response_body text,
    error_message text,
    requested_by_user_id varchar(36) REFERENCES security_users(id),
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_pam_ai_calls_status CHECK (status IN ('ok', 'timeout', 'refused', 'malformed', 'error')),
    CONSTRAINT ck_pam_ai_calls_tokens CHECK (input_tokens >= 0 AND output_tokens >= 0)
);
CREATE INDEX IF NOT EXISTS ix_pam_ai_calls_document ON pam_ai_calls (document_id, created_at);
CREATE INDEX IF NOT EXISTS ix_pam_ai_calls_run ON pam_ai_calls (run_id) WHERE run_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS ix_pam_ai_calls_scope ON pam_ai_calls (organisation_id, legal_entity_id, created_at DESC);

COMMIT;
