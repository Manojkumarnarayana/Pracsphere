BEGIN;

CREATE TABLE pulse_report_shares (
    id varchar(36) PRIMARY KEY,
    artifact_id varchar(36) NOT NULL REFERENCES pulse_report_export_artifacts(id) ON DELETE CASCADE,
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    token_hash varchar(64) NOT NULL UNIQUE,
    token_last4 varchar(4) NOT NULL,
    recipient_name varchar(160),
    recipient_email varchar(320),
    delivery_note text,
    status varchar(20) NOT NULL DEFAULT 'active',
    expires_at timestamptz NOT NULL,
    max_downloads integer NOT NULL DEFAULT 5,
    download_count integer NOT NULL DEFAULT 0,
    created_by_user_id varchar(36) REFERENCES security_users(id),
    created_at timestamptz NOT NULL DEFAULT now(),
    revoked_by_user_id varchar(36) REFERENCES security_users(id),
    revoked_at timestamptz,
    revoke_reason text,
    CHECK (status IN ('active','revoked')),
    CHECK (max_downloads >= 1 AND max_downloads <= 100),
    CHECK (download_count >= 0)
);

CREATE INDEX ix_pulse_report_shares_artifact ON pulse_report_shares(artifact_id);
CREATE INDEX ix_pulse_report_shares_entity ON pulse_report_shares(legal_entity_id);
CREATE INDEX ix_pulse_report_shares_expiry ON pulse_report_shares(expires_at);
CREATE INDEX ix_pulse_report_shares_status ON pulse_report_shares(status);

CREATE TABLE pulse_report_share_download_events (
    id varchar(36) PRIMARY KEY,
    share_id varchar(36) NOT NULL REFERENCES pulse_report_shares(id) ON DELETE CASCADE,
    artifact_id varchar(36) NOT NULL REFERENCES pulse_report_export_artifacts(id),
    downloaded_at timestamptz NOT NULL DEFAULT now(),
    request_id varchar(80),
    user_agent varchar(500)
);

CREATE INDEX ix_pulse_report_share_download_events_share
    ON pulse_report_share_download_events(share_id);
CREATE INDEX ix_pulse_report_share_download_events_artifact
    ON pulse_report_share_download_events(artifact_id);
CREATE INDEX ix_pulse_report_share_download_events_time
    ON pulse_report_share_download_events(downloaded_at DESC);

COMMIT;
