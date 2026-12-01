BEGIN;

CREATE TABLE pulse_report_notification_incident_policies (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    warning_ack_sla_minutes integer NOT NULL DEFAULT 60,
    critical_ack_sla_minutes integer NOT NULL DEFAULT 15,
    warning_resolution_sla_minutes integer NOT NULL DEFAULT 1440,
    critical_resolution_sla_minutes integer NOT NULL DEFAULT 240,
    postmortem_required_for_critical boolean NOT NULL DEFAULT true,
    active boolean NOT NULL DEFAULT true,
    updated_by_user_id varchar(36) REFERENCES security_users(id),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (legal_entity_id),
    CHECK (warning_ack_sla_minutes BETWEEN 1 AND 10080),
    CHECK (critical_ack_sla_minutes BETWEEN 1 AND 10080),
    CHECK (warning_resolution_sla_minutes BETWEEN 1 AND 43200),
    CHECK (critical_resolution_sla_minutes BETWEEN 1 AND 43200),
    CHECK (critical_ack_sla_minutes <= warning_ack_sla_minutes),
    CHECK (critical_resolution_sla_minutes <= warning_resolution_sla_minutes)
);

CREATE INDEX ix_pulse_notification_incident_policy_entity
    ON pulse_report_notification_incident_policies(legal_entity_id);

CREATE TABLE pulse_report_notification_incident_events (
    id varchar(36) PRIMARY KEY,
    fingerprint varchar(64) NOT NULL UNIQUE,
    incident_id varchar(36) NOT NULL REFERENCES pulse_report_notification_incidents(id) ON DELETE CASCADE,
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    event_type varchar(60) NOT NULL,
    actor_user_id varchar(36) REFERENCES security_users(id),
    details_json jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX ix_pulse_notification_incident_events_incident
    ON pulse_report_notification_incident_events(incident_id, created_at DESC);
CREATE INDEX ix_pulse_notification_incident_events_entity
    ON pulse_report_notification_incident_events(legal_entity_id, created_at DESC);

CREATE TABLE pulse_report_notification_postmortems (
    id varchar(36) PRIMARY KEY,
    incident_id varchar(36) NOT NULL UNIQUE REFERENCES pulse_report_notification_incidents(id) ON DELETE CASCADE,
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    status varchar(20) NOT NULL DEFAULT 'draft',
    summary text NOT NULL DEFAULT '',
    impact text NOT NULL DEFAULT '',
    root_cause text NOT NULL DEFAULT '',
    corrective_actions_json jsonb NOT NULL DEFAULT '[]'::jsonb,
    created_by_user_id varchar(36) REFERENCES security_users(id),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_by_user_id varchar(36) REFERENCES security_users(id),
    updated_at timestamptz NOT NULL DEFAULT now(),
    finalized_by_user_id varchar(36) REFERENCES security_users(id),
    finalized_at timestamptz,
    CHECK (status IN ('draft','final'))
);

CREATE INDEX ix_pulse_notification_postmortems_entity
    ON pulse_report_notification_postmortems(legal_entity_id, status);

COMMIT;
