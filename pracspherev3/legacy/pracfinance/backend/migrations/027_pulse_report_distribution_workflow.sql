BEGIN;

CREATE TABLE pulse_report_recipient_groups (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    code varchar(60) NOT NULL,
    name varchar(160) NOT NULL,
    active boolean NOT NULL DEFAULT true,
    created_by_user_id varchar(36) REFERENCES security_users(id),
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (legal_entity_id, code)
);

CREATE INDEX ix_pulse_report_recipient_groups_entity
    ON pulse_report_recipient_groups(legal_entity_id);

CREATE TABLE pulse_report_recipient_group_members (
    id varchar(36) PRIMARY KEY,
    group_id varchar(36) NOT NULL REFERENCES pulse_report_recipient_groups(id) ON DELETE CASCADE,
    name varchar(160),
    email varchar(320) NOT NULL,
    active boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (group_id, email)
);

CREATE INDEX ix_pulse_report_recipient_group_members_group
    ON pulse_report_recipient_group_members(group_id);

CREATE TABLE pulse_report_distributions (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    snapshot_id varchar(36) NOT NULL REFERENCES pulse_report_snapshots(id),
    artifact_id varchar(36) NOT NULL REFERENCES pulse_report_export_artifacts(id),
    recipient_group_id varchar(36) REFERENCES pulse_report_recipient_groups(id),
    audience_type varchar(30) NOT NULL DEFAULT 'management',
    subject varchar(300) NOT NULL,
    message text,
    status varchar(30) NOT NULL DEFAULT 'draft',
    expires_in_days integer NOT NULL DEFAULT 7,
    max_downloads integer NOT NULL DEFAULT 5,
    requested_by_user_id varchar(36) NOT NULL REFERENCES security_users(id),
    requested_at timestamptz NOT NULL DEFAULT now(),
    submitted_at timestamptz,
    approved_by_user_id varchar(36) REFERENCES security_users(id),
    approved_at timestamptz,
    approval_note text,
    released_by_user_id varchar(36) REFERENCES security_users(id),
    released_at timestamptz,
    revoked_by_user_id varchar(36) REFERENCES security_users(id),
    revoked_at timestamptz,
    revoke_reason text,
    CHECK (audience_type IN ('board','management','other')),
    CHECK (status IN ('draft','pending_approval','approved','rejected','released','revoked')),
    CHECK (expires_in_days BETWEEN 1 AND 365),
    CHECK (max_downloads BETWEEN 1 AND 100)
);

CREATE INDEX ix_pulse_report_distributions_entity
    ON pulse_report_distributions(legal_entity_id);
CREATE INDEX ix_pulse_report_distributions_snapshot
    ON pulse_report_distributions(snapshot_id);
CREATE INDEX ix_pulse_report_distributions_artifact
    ON pulse_report_distributions(artifact_id);
CREATE INDEX ix_pulse_report_distributions_status
    ON pulse_report_distributions(status);

CREATE TABLE pulse_report_distribution_recipients (
    id varchar(36) PRIMARY KEY,
    distribution_id varchar(36) NOT NULL REFERENCES pulse_report_distributions(id) ON DELETE CASCADE,
    name varchar(160),
    email varchar(320) NOT NULL,
    status varchar(30) NOT NULL DEFAULT 'pending',
    share_id varchar(36) REFERENCES pulse_report_shares(id),
    acknowledged_at timestamptz,
    last_delivery_at timestamptz,
    delivery_count integer NOT NULL DEFAULT 0,
    UNIQUE (distribution_id, email),
    CHECK (status IN ('pending','link_ready','delivered','acknowledged','revoked')),
    CHECK (delivery_count >= 0)
);

CREATE INDEX ix_pulse_report_distribution_recipients_distribution
    ON pulse_report_distribution_recipients(distribution_id);
CREATE INDEX ix_pulse_report_distribution_recipients_share
    ON pulse_report_distribution_recipients(share_id);

CREATE TABLE pulse_report_distribution_deliveries (
    id varchar(36) PRIMARY KEY,
    distribution_recipient_id varchar(36) NOT NULL REFERENCES pulse_report_distribution_recipients(id) ON DELETE CASCADE,
    channel varchar(20) NOT NULL DEFAULT 'email',
    status varchar(30) NOT NULL DEFAULT 'prepared',
    provider varchar(80),
    provider_message_id varchar(255),
    error_message text,
    prepared_at timestamptz NOT NULL DEFAULT now(),
    sent_at timestamptz,
    CHECK (channel IN ('email')),
    CHECK (status IN ('prepared','sent','failed'))
);

CREATE INDEX ix_pulse_report_distribution_deliveries_recipient
    ON pulse_report_distribution_deliveries(distribution_recipient_id);
CREATE INDEX ix_pulse_report_distribution_deliveries_status
    ON pulse_report_distribution_deliveries(status);

CREATE TABLE pulse_report_distribution_schedules (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    recipient_group_id varchar(36) NOT NULL REFERENCES pulse_report_recipient_groups(id),
    code varchar(60) NOT NULL,
    name varchar(160) NOT NULL,
    audience_type varchar(30) NOT NULL DEFAULT 'management',
    format varchar(10) NOT NULL DEFAULT 'pdf',
    subject_template varchar(300) NOT NULL,
    cadence_rrule varchar(500) NOT NULL,
    next_run_at timestamptz NOT NULL,
    last_run_at timestamptz,
    active boolean NOT NULL DEFAULT true,
    created_by_user_id varchar(36) REFERENCES security_users(id),
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (legal_entity_id, code),
    CHECK (audience_type IN ('board','management','other')),
    CHECK (format IN ('pdf','xlsx'))
);

CREATE INDEX ix_pulse_report_distribution_schedules_entity
    ON pulse_report_distribution_schedules(legal_entity_id);
CREATE INDEX ix_pulse_report_distribution_schedules_next_run
    ON pulse_report_distribution_schedules(next_run_at);

COMMIT;
