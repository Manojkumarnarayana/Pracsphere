BEGIN;

-- gap1 P1-02 (lead -> engagement -> job -> invoice; docs/gap-implementation-1/P1-02/STUDY.md section 4 item 4, PLATFORM-CONTRACTS.md contract 10 "Lifecycle").
--
-- engagement_billing_requests: one row per (engagement_id, service_code). pracworkos (job billing item / job completed) and pracROC (work order closed)
-- ask PracFinance to bill an engagement service with POST /api/int/billing-requests; the row keeps the outcome
-- (invoice_drafted | needs_customer | needs_fee | failed, with a message for the person who fixes it), the DRAFT invoice it created, and whether that invoice was
-- registered with PracHub as an engagement link (link_status pending | registered | failed). The unique key is what stops the job and the ROC work order for
-- the same service from billing twice. Ids are PracHub's (engagement_id, party_id) and pracworkos' (job_id), stored as text, never copied details.
--
-- Additive and re-runnable. Rollback: migrations/rollback/189_p102_engagement_billing.down.sql (drops the bookkeeping rows; invoices created stay).

CREATE TABLE IF NOT EXISTS engagement_billing_requests (
    id varchar(36) PRIMARY KEY,
    engagement_id varchar(64) NOT NULL,
    service_code varchar(80) NOT NULL,
    engagement_reference varchar(80),
    party_id varchar(64),
    source_app varchar(40) NOT NULL,
    source_type varchar(40) NOT NULL,
    source_id varchar(64) NOT NULL,
    source_label varchar(200),
    job_id varchar(64),
    status varchar(24) NOT NULL DEFAULT 'failed',
    message text,
    organisation_id varchar(36) REFERENCES organisations(id),
    legal_entity_id varchar(36) REFERENCES legal_entities(id),
    customer_id varchar(36) REFERENCES customers(id),
    invoice_id varchar(36) REFERENCES invoices(id),
    link_status varchar(16) NOT NULL DEFAULT 'pending',
    link_error text,
    attempts integer NOT NULL DEFAULT 0,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_engagement_billing_requests_service UNIQUE (engagement_id, service_code),
    CONSTRAINT ck_engagement_billing_requests_status CHECK (status IN ('invoice_drafted', 'needs_customer', 'needs_fee', 'failed')),
    CONSTRAINT ck_engagement_billing_requests_link_status CHECK (link_status IN ('pending', 'registered', 'failed'))
);
CREATE INDEX IF NOT EXISTS ix_engagement_billing_requests_invoice ON engagement_billing_requests (invoice_id);
CREATE INDEX IF NOT EXISTS ix_engagement_billing_requests_link_retry ON engagement_billing_requests (link_status) WHERE invoice_id IS NOT NULL;

COMMIT;
