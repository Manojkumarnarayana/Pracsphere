BEGIN;

ALTER TABLE pulse_report_notification_incident_policies
 ADD COLUMN risk_committee_terminal_governance_access_anomaly_ack_due_hours integer NOT NULL DEFAULT 4,
 ADD COLUMN risk_committee_terminal_governance_access_anomaly_investigation_due_hours integer NOT NULL DEFAULT 24;

ALTER TABLE pulse_report_notification_incident_policies
 ADD CONSTRAINT ck_pulse_terminal_governance_access_anomaly_ack_hours CHECK (risk_committee_terminal_governance_access_anomaly_ack_due_hours BETWEEN 1 AND 168),
 ADD CONSTRAINT ck_pulse_terminal_governance_access_anomaly_investigation_hours CHECK (risk_committee_terminal_governance_access_anomaly_investigation_due_hours BETWEEN 1 AND 720);

CREATE TABLE pulse_terminal_governance_access_investigations (
 id varchar(36) PRIMARY KEY,
 access_event_id varchar(36) NOT NULL UNIQUE REFERENCES pulse_terminal_governance_access_events(id) ON DELETE CASCADE,
 access_request_id varchar(36) NOT NULL REFERENCES pulse_terminal_governance_access_requests(id) ON DELETE CASCADE,
 retention_id varchar(36) NOT NULL REFERENCES pulse_terminal_governance_retentions(id) ON DELETE CASCADE,
 closure_id varchar(36) NOT NULL REFERENCES pulse_terminal_governance_closures(id) ON DELETE CASCADE,
 legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
 actor_user_id varchar(36) NOT NULL REFERENCES security_users(id),
 access_action_snapshot varchar(24) NOT NULL,
 request_reference_snapshot varchar(240) NOT NULL,
 closure_package_sha256_snapshot varchar(64) NOT NULL,
 anomaly_reason text NOT NULL,
 status varchar(24) NOT NULL DEFAULT 'open',
 acknowledgement_due_at timestamptz NOT NULL,
 acknowledged_by_user_id varchar(36) REFERENCES security_users(id),
 acknowledged_at timestamptz,
 investigation_due_at timestamptz NOT NULL,
 investigation_scope text,
 investigation_started_at timestamptz,
 grant_revoked_at timestamptz NOT NULL,
 disposition varchar(32),
 findings text,
 corrective_actions_json jsonb NOT NULL DEFAULT '[]'::jsonb,
 resolved_by_user_id varchar(36) REFERENCES security_users(id),
 resolved_at timestamptz,
 created_at timestamptz NOT NULL DEFAULT now(),
 updated_at timestamptz NOT NULL DEFAULT now(),
 CONSTRAINT ck_pulse_terminal_governance_access_investigation_status CHECK (status IN ('open','acknowledged','investigating','resolved')),
 CONSTRAINT ck_pulse_terminal_governance_access_investigation_disposition CHECK (disposition IS NULL OR disposition IN ('false_positive','policy_breach','unauthorized_access','security_incident'))
);

CREATE INDEX ix_pulse_terminal_governance_access_investigation_entity ON pulse_terminal_governance_access_investigations(legal_entity_id);
CREATE INDEX ix_pulse_terminal_governance_access_investigation_status ON pulse_terminal_governance_access_investigations(status);
CREATE INDEX ix_pulse_terminal_governance_access_investigation_due ON pulse_terminal_governance_access_investigations(legal_entity_id,investigation_due_at) WHERE status IN ('open','acknowledged','investigating');

COMMIT;