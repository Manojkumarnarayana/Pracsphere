BEGIN;

ALTER TABLE pulse_report_notification_incident_policies
 ADD COLUMN risk_committee_terminal_governance_access_breach_effectiveness_review_days integer NOT NULL DEFAULT 30;

ALTER TABLE pulse_report_notification_incident_policies
 ADD CONSTRAINT ck_pulse_access_breach_effectiveness_days CHECK (risk_committee_terminal_governance_access_breach_effectiveness_review_days BETWEEN 1 AND 365);

CREATE TABLE pulse_terminal_governance_access_remediation_effectiveness (
 id varchar(36) PRIMARY KEY,
 remediation_id varchar(36) NOT NULL UNIQUE REFERENCES pulse_terminal_governance_access_remediations(id) ON DELETE CASCADE,
 investigation_id varchar(36) NOT NULL REFERENCES pulse_terminal_governance_access_investigations(id) ON DELETE CASCADE,
 access_event_id varchar(36) NOT NULL REFERENCES pulse_terminal_governance_access_events(id) ON DELETE CASCADE,
 access_request_id varchar(36) NOT NULL REFERENCES pulse_terminal_governance_access_requests(id) ON DELETE CASCADE,
 retention_id varchar(36) NOT NULL REFERENCES pulse_terminal_governance_retentions(id) ON DELETE CASCADE,
 closure_id varchar(36) NOT NULL REFERENCES pulse_terminal_governance_closures(id) ON DELETE CASCADE,
 legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
 actor_user_id varchar(36) NOT NULL REFERENCES security_users(id),
 access_action_snapshot varchar(24) NOT NULL,
 request_reference_snapshot varchar(240) NOT NULL,
 closure_package_sha256_snapshot varchar(64) NOT NULL,
 breach_disposition_snapshot varchar(32) NOT NULL,
 status varchar(24) NOT NULL DEFAULT 'pending',
 review_due_at timestamptz NOT NULL,
 observation_window_days integer NOT NULL DEFAULT 30,
 recurrence_count integer NOT NULL DEFAULT 0,
 recurrence_event_ids_json jsonb NOT NULL DEFAULT '[]'::jsonb,
 first_recurrence_at timestamptz,
 last_recurrence_at timestamptz,
 review_note text,
 reviewed_by_user_id varchar(36) REFERENCES security_users(id),
 reviewed_at timestamptz,
 created_at timestamptz NOT NULL DEFAULT now(),
 updated_at timestamptz NOT NULL DEFAULT now(),
 CONSTRAINT ck_pulse_access_breach_effectiveness_status CHECK (status IN ('pending','attention_required','effective','ineffective')),
 CONSTRAINT ck_pulse_access_breach_effectiveness_window CHECK (observation_window_days BETWEEN 1 AND 365),
 CONSTRAINT ck_pulse_access_breach_effectiveness_recurrence CHECK (recurrence_count >= 0)
);

CREATE INDEX ix_pulse_access_breach_effectiveness_entity ON pulse_terminal_governance_access_remediation_effectiveness(legal_entity_id);
CREATE INDEX ix_pulse_access_breach_effectiveness_status ON pulse_terminal_governance_access_remediation_effectiveness(status);
CREATE INDEX ix_pulse_access_breach_effectiveness_due ON pulse_terminal_governance_access_remediation_effectiveness(legal_entity_id,review_due_at) WHERE status IN ('pending','attention_required');

COMMIT;
