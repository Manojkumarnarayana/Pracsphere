BEGIN;
ALTER TABLE pulse_report_notification_incident_policies
 ADD COLUMN risk_committee_terminal_governance_access_breach_failure_ack_due_hours integer NOT NULL DEFAULT 4,
 ADD COLUMN risk_committee_terminal_governance_access_breach_failure_action_due_hours integer NOT NULL DEFAULT 24;

ALTER TABLE pulse_report_notification_incident_policies
 ADD CONSTRAINT ck_pulse_access_breach_failure_ack_hours CHECK (risk_committee_terminal_governance_access_breach_failure_ack_due_hours BETWEEN 1 AND 168),
 ADD CONSTRAINT ck_pulse_access_breach_failure_action_hours CHECK (risk_committee_terminal_governance_access_breach_failure_action_due_hours BETWEEN 1 AND 720);

CREATE TABLE pulse_terminal_governance_access_remediation_failures (
 id varchar(36) PRIMARY KEY,
 source_effectiveness_review_id varchar(36) NOT NULL UNIQUE REFERENCES pulse_terminal_governance_access_remediation_effectiveness(id) ON DELETE CASCADE,
 remediation_id varchar(36) NOT NULL REFERENCES pulse_terminal_governance_access_remediations(id) ON DELETE CASCADE,
 investigation_id varchar(36) NOT NULL REFERENCES pulse_terminal_governance_access_investigations(id) ON DELETE CASCADE,
 access_event_id varchar(36) NOT NULL REFERENCES pulse_terminal_governance_access_events(id) ON DELETE CASCADE,
 access_request_id varchar(36) NOT NULL REFERENCES pulse_terminal_governance_access_requests(id) ON DELETE CASCADE,
 retention_id varchar(36) NOT NULL REFERENCES pulse_terminal_governance_retentions(id) ON DELETE CASCADE,
 closure_id varchar(36) NOT NULL REFERENCES pulse_terminal_governance_closures(id) ON DELETE CASCADE,
 legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
 breach_disposition_snapshot varchar(32) NOT NULL,
 closure_package_sha256_snapshot varchar(64) NOT NULL,
 recurrence_count_snapshot integer NOT NULL DEFAULT 0,
 recurrence_event_ids_json jsonb NOT NULL DEFAULT '[]'::jsonb,
 revoked_access_request_ids_json jsonb NOT NULL DEFAULT '[]'::jsonb,
 moratorium_active boolean NOT NULL DEFAULT true,
 status varchar(20) NOT NULL DEFAULT 'open',
 reason text NOT NULL,
 acknowledgement_due_at timestamptz NOT NULL,
 acknowledged_by_user_id varchar(36) REFERENCES security_users(id),
 acknowledged_at timestamptz,
 action_due_at timestamptz NOT NULL,
 terminal_action varchar(64),
 action_note text,
 actioned_by_user_id varchar(36) REFERENCES security_users(id),
 actioned_at timestamptz,
 created_at timestamptz NOT NULL DEFAULT now(),
 updated_at timestamptz NOT NULL DEFAULT now(),
 CONSTRAINT ck_pulse_access_breach_failure_status CHECK (status IN ('open','acknowledged','actioned')),
 CONSTRAINT ck_pulse_access_breach_failure_action CHECK (terminal_action IS NULL OR terminal_action IN ('commission_independent_forensic_review','notify_regulatory_or_statutory_authority','continue_evidence_access_moratorium')),
 CONSTRAINT ck_pulse_access_breach_failure_recurrence CHECK (recurrence_count_snapshot >= 0)
);
CREATE INDEX ix_pulse_access_breach_failure_entity ON pulse_terminal_governance_access_remediation_failures(legal_entity_id);
CREATE INDEX ix_pulse_access_breach_failure_status ON pulse_terminal_governance_access_remediation_failures(status);
CREATE INDEX ix_pulse_access_breach_failure_closure ON pulse_terminal_governance_access_remediation_failures(closure_id,moratorium_active);
COMMIT;
