BEGIN;

ALTER TABLE pulse_report_notification_incident_policies
    ADD COLUMN risk_committee_board_failure_ack_due_hours integer NOT NULL DEFAULT 4,
    ADD COLUMN risk_committee_board_failure_direction_due_hours integer NOT NULL DEFAULT 24;

ALTER TABLE pulse_report_notification_incident_policies
    ADD CONSTRAINT ck_pulse_board_failure_ack_hours
        CHECK (risk_committee_board_failure_ack_due_hours BETWEEN 1 AND 168),
    ADD CONSTRAINT ck_pulse_board_failure_direction_hours
        CHECK (risk_committee_board_failure_direction_due_hours BETWEEN 1 AND 168);

CREATE TABLE pulse_report_notification_risk_committee_board_failure_e_f0c1bf (
    id varchar(36) PRIMARY KEY,
    source_effectiveness_review_id varchar(36) NOT NULL UNIQUE REFERENCES pulse_report_notification_risk_committee_executive_inter_c18137(id) ON DELETE CASCADE,
    executive_intervention_id varchar(36) NOT NULL REFERENCES pulse_report_notification_risk_committee_executive_inter_fe9e4f(id) ON DELETE CASCADE,
    persistent_failure_id varchar(36) NOT NULL REFERENCES pulse_report_notification_risk_committee_persistent_stru_31e710(id) ON DELETE CASCADE,
    escalation_id varchar(36) NOT NULL REFERENCES pulse_report_notification_risk_committee_assurance_repea_343288(id) ON DELETE CASCADE,
    directive_id varchar(36) NOT NULL REFERENCES pulse_report_notification_risk_committee_directives(id) ON DELETE CASCADE,
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    remediation_iteration integer NOT NULL,
    recurrence_key varchar(240) NOT NULL,
    executive_decision_snapshot varchar(48) NOT NULL,
    status varchar(24) NOT NULL DEFAULT 'open',
    reason text NOT NULL,
    acknowledgement_due_at timestamptz NOT NULL,
    direction_due_at timestamptz NOT NULL,
    acknowledged_by_user_id varchar(36) REFERENCES security_users(id),
    acknowledged_at timestamptz,
    board_direction varchar(64),
    direction_note text,
    directed_by_user_id varchar(36) REFERENCES security_users(id),
    directed_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_pulse_board_failure_status
        CHECK (status IN ('open','acknowledged','directed')),
    CONSTRAINT ck_pulse_board_failure_iteration
        CHECK (remediation_iteration >= 1),
    CONSTRAINT ck_pulse_board_failure_direction
        CHECK (
            board_direction IS NULL OR
            board_direction IN (
                'commission_independent_external_review',
                'mandate_control_environment_replacement',
                'suspend_or_exit_affected_process'
            )
        )
);

CREATE INDEX ix_pulse_board_failure_entity
    ON pulse_report_notification_risk_committee_board_failure_e_f0c1bf(legal_entity_id);
CREATE INDEX ix_pulse_board_failure_status
    ON pulse_report_notification_risk_committee_board_failure_e_f0c1bf(status);
CREATE INDEX ix_pulse_board_failure_ack_due
    ON pulse_report_notification_risk_committee_board_failure_e_f0c1bf(legal_entity_id, acknowledgement_due_at)
    WHERE status = 'open';
CREATE INDEX ix_pulse_board_failure_direction_due
    ON pulse_report_notification_risk_committee_board_failure_e_f0c1bf(legal_entity_id, direction_due_at)
    WHERE status IN ('open','acknowledged');

COMMIT;
