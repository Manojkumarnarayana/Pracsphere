BEGIN;

ALTER TABLE pulse_report_notification_incident_policies
    ADD COLUMN risk_committee_terminal_disposition_effectiveness_review_days integer NOT NULL DEFAULT 90;

ALTER TABLE pulse_report_notification_incident_policies
    ADD CONSTRAINT ck_pulse_terminal_disposition_effectiveness_days
        CHECK (risk_committee_terminal_disposition_effectiveness_review_days BETWEEN 1 AND 365);

CREATE TABLE pulse_report_notification_risk_committee_terminal_dispos_03ad38 (
    id varchar(36) PRIMARY KEY,
    terminal_disposition_implementation_id varchar(36) NOT NULL UNIQUE REFERENCES pulse_report_notification_risk_committee_terminal_dispos_8f68cc(id) ON DELETE CASCADE,
    terminal_failure_id varchar(36) NOT NULL REFERENCES pulse_report_notification_risk_committee_terminal_failur_d96929(id) ON DELETE CASCADE,
    source_board_effectiveness_review_id varchar(36) NOT NULL REFERENCES pulse_report_notification_risk_committee_board_direction_b2f112(id) ON DELETE CASCADE,
    board_direction_implementation_id varchar(36) NOT NULL REFERENCES pulse_report_notification_risk_committee_board_direction_5dbd4a(id) ON DELETE CASCADE,
    board_failure_id varchar(36) NOT NULL REFERENCES pulse_report_notification_risk_committee_board_failure_e_f0c1bf(id) ON DELETE CASCADE,
    source_effectiveness_review_id varchar(36) NOT NULL REFERENCES pulse_report_notification_risk_committee_executive_inter_c18137(id) ON DELETE CASCADE,
    executive_intervention_id varchar(36) NOT NULL REFERENCES pulse_report_notification_risk_committee_executive_inter_fe9e4f(id) ON DELETE CASCADE,
    persistent_failure_id varchar(36) NOT NULL REFERENCES pulse_report_notification_risk_committee_persistent_stru_31e710(id) ON DELETE CASCADE,
    escalation_id varchar(36) NOT NULL REFERENCES pulse_report_notification_risk_committee_assurance_repea_343288(id) ON DELETE CASCADE,
    directive_id varchar(36) NOT NULL REFERENCES pulse_report_notification_risk_committee_directives(id) ON DELETE CASCADE,
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    remediation_iteration integer NOT NULL,
    recurrence_key varchar(240) NOT NULL,
    executive_decision_snapshot varchar(48) NOT NULL,
    board_direction_snapshot varchar(64) NOT NULL,
    final_disposition_snapshot varchar(64) NOT NULL,
    status varchar(24) NOT NULL DEFAULT 'pending',
    review_due_at timestamptz NOT NULL,
    observation_window_days integer NOT NULL,
    recurrence_count integer NOT NULL DEFAULT 0,
    recurrence_noncompliance_ids_json jsonb NOT NULL DEFAULT '[]'::jsonb,
    first_recurrence_at timestamptz,
    last_recurrence_at timestamptz,
    review_note text,
    reviewed_by_user_id varchar(36) REFERENCES security_users(id),
    reviewed_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_pulse_terminal_disposition_effectiveness_status
        CHECK (status IN ('pending','attention_required','effective','ineffective')),
    CONSTRAINT ck_pulse_terminal_disposition_effectiveness_iteration
        CHECK (remediation_iteration >= 1),
    CONSTRAINT ck_pulse_terminal_disposition_effectiveness_window
        CHECK (observation_window_days BETWEEN 1 AND 365),
    CONSTRAINT ck_pulse_terminal_disposition_effectiveness_recurrence_count
        CHECK (recurrence_count >= 0)
);

CREATE INDEX ix_pulse_terminal_disposition_effectiveness_entity
    ON pulse_report_notification_risk_committee_terminal_dispos_03ad38(legal_entity_id);
CREATE INDEX ix_pulse_terminal_disposition_effectiveness_status
    ON pulse_report_notification_risk_committee_terminal_dispos_03ad38(status);
CREATE INDEX ix_pulse_terminal_disposition_effectiveness_due
    ON pulse_report_notification_risk_committee_terminal_dispos_03ad38(legal_entity_id, review_due_at)
    WHERE status IN ('pending','attention_required');
CREATE INDEX ix_pulse_terminal_disposition_effectiveness_recurrence
    ON pulse_report_notification_risk_committee_terminal_dispos_03ad38(legal_entity_id, recurrence_key);

COMMIT;
