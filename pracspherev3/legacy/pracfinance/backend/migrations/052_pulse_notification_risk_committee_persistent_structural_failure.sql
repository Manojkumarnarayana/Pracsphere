BEGIN;

ALTER TABLE pulse_report_notification_incident_policies
    ADD COLUMN risk_committee_persistent_structural_failure_ack_due_hours integer NOT NULL DEFAULT 4,
    ADD COLUMN risk_committee_persistent_structural_failure_decision_due_hours integer NOT NULL DEFAULT 24;

ALTER TABLE pulse_report_notification_incident_policies
    ADD CONSTRAINT ck_pulse_persistent_structural_failure_ack_hours
        CHECK (risk_committee_persistent_structural_failure_ack_due_hours BETWEEN 1 AND 168),
    ADD CONSTRAINT ck_pulse_persistent_structural_failure_decision_hours
        CHECK (risk_committee_persistent_structural_failure_decision_due_hours BETWEEN 1 AND 168);

CREATE TABLE pulse_report_notification_risk_committee_persistent_stru_31e710 (
    id varchar(36) PRIMARY KEY,
    source_rework_effectiveness_review_id varchar(36) NOT NULL UNIQUE REFERENCES pulse_report_notification_risk_committee_structural_rewo_2a2ee3(id) ON DELETE CASCADE,
    structural_rework_id varchar(36) NOT NULL REFERENCES pulse_report_notification_risk_committee_structural_reworks(id) ON DELETE CASCADE,
    source_effectiveness_review_id varchar(36) NOT NULL REFERENCES pulse_report_notification_risk_committee_structural_effe_c862a2(id) ON DELETE CASCADE,
    structural_remediation_id varchar(36) NOT NULL REFERENCES pulse_report_notification_risk_committee_structural_reme_1d3bf4(id) ON DELETE CASCADE,
    escalation_id varchar(36) NOT NULL REFERENCES pulse_report_notification_risk_committee_assurance_repea_343288(id) ON DELETE CASCADE,
    directive_id varchar(36) NOT NULL REFERENCES pulse_report_notification_risk_committee_directives(id) ON DELETE CASCADE,
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    remediation_iteration integer NOT NULL,
    recurrence_key varchar(240) NOT NULL,
    status varchar(24) NOT NULL DEFAULT 'open',
    reason text NOT NULL,
    acknowledgement_due_at timestamptz NOT NULL,
    decision_due_at timestamptz NOT NULL,
    acknowledged_by_user_id varchar(36) REFERENCES security_users(id),
    acknowledged_at timestamptz,
    executive_decision varchar(48),
    decision_note text,
    decided_by_user_id varchar(36) REFERENCES security_users(id),
    decided_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_pulse_persistent_structural_failure_status
        CHECK (status IN ('open','acknowledged','decided')),
    CONSTRAINT ck_pulse_persistent_structural_failure_iteration
        CHECK (remediation_iteration >= 1),
    CONSTRAINT ck_pulse_persistent_structural_failure_decision
        CHECK (
            executive_decision IS NULL OR
            executive_decision IN ('mandate_system_redesign','transfer_control_ownership','suspend_affected_process')
        )
);

CREATE INDEX ix_pulse_persistent_structural_failure_entity
    ON pulse_report_notification_risk_committee_persistent_stru_31e710(legal_entity_id);
CREATE INDEX ix_pulse_persistent_structural_failure_status
    ON pulse_report_notification_risk_committee_persistent_stru_31e710(status);
CREATE INDEX ix_pulse_persistent_structural_failure_ack_due
    ON pulse_report_notification_risk_committee_persistent_stru_31e710(legal_entity_id, acknowledgement_due_at)
    WHERE status = 'open';
CREATE INDEX ix_pulse_persistent_structural_failure_decision_due
    ON pulse_report_notification_risk_committee_persistent_stru_31e710(legal_entity_id, decision_due_at)
    WHERE status IN ('open','acknowledged');

COMMIT;
