BEGIN;

-- Shared rate limiter (PAM-049; GAP-PAM-47; decisions X1 to X4). Every statement is idempotent so the file can be applied twice.
-- Identifiers are at most 63 characters (checked by TT-PAM-004-01).
--
-- pam_rate_buckets  one token bucket per (bucket, organisation, company, person). Every API process spends from the same row, so the allowance is the limit and not the limit times
--                   the number of processes. The row holds the tokens left and when they were last topped up; a bucket refills continuously at capacity / window_seconds per second up to
--                   capacity. The time is the DATABASE clock (statement_timestamp), never the clock of an API process, so processes on different machines cannot disagree about it. The
--                   person is stored as a hash (the row is a counter, not a record of who did what). granted_total and refused_total are lifetime counters of the row, read by operators.
--                   The table is updated on every limited request, so it is built for that: a low fill factor and no index on a column the update changes (refreshed_at, tokens), which
--                   lets PostgreSQL do heap-only updates, and a vacuum that starts early. The purge reads the whole table, which holds one row per active person and bucket.
--                   A row that has been idle for two windows is a full bucket and is the same as no row; the limiter deletes such rows in small batches.

CREATE TABLE IF NOT EXISTS pam_rate_buckets (
    key_hash varchar(64) PRIMARY KEY,
    bucket varchar(32) NOT NULL,
    organisation_id varchar(64) NOT NULL DEFAULT '',
    legal_entity_id varchar(64) NOT NULL DEFAULT '',
    capacity integer NOT NULL,
    window_seconds integer NOT NULL,
    tokens double precision NOT NULL,
    refreshed_at timestamptz NOT NULL,
    last_granted boolean NOT NULL DEFAULT true,
    granted_total bigint NOT NULL DEFAULT 0,
    refused_total bigint NOT NULL DEFAULT 0,
    created_at timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE pam_rate_buckets SET (fillfactor = 60, autovacuum_vacuum_scale_factor = 0.02, autovacuum_vacuum_threshold = 50);
CREATE INDEX IF NOT EXISTS ix_pam_rate_buckets_scope ON pam_rate_buckets (organisation_id, legal_entity_id, bucket);

COMMIT;
