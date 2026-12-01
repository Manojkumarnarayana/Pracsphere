BEGIN;

ALTER TABLE pulse_report_notification_incident_policies
    ADD COLUMN risk_committee_terminal_oversight_authority_disposition_effectiveness_review_days integer NOT NULL DEFAULT 90;

ALTER TABLE pulse_report_notification_incident_policies
    ADD CONSTRAINT ck_pulse_terminal_oversight_authority_disposition_effect_55269d
        CHECK (risk_committee_terminal_oversight_authority_disposition_effectiveness_review_days BETWEEN 1 AND 365);

CREATE TABLE pulse_report_notification_risk_committee_terminal_oversi_37ec97 (
    id varchar(36) PRIMARY KEY,
    authority_disposition_implementation_id varchar(36) NOT NULL UNIQUE REFERENCES pulse_report_notification_risk_committee_terminal_oversi_f92e88(id) ON DELETE CASCADE,
    authority_direction_failure_id varchar(36) NOT NULL REFERENCES pulse_report_notification_risk_committee_terminal_oversi_eb6f9b(id) ON DELETE CASCADE,
    source_effectiveness_review_id varchar(36) NOT NULL REFERENCES pulse_report_notification_risk_committee_terminal_oversi_30a0d2(id) ON DELETE CASCADE,
    authority_direction_implementation_id varchar(36) NOT NULL REFERENCES pulse_report_notification_risk_committee_terminal_oversi_66d1a8(id) ON DELETE CASCADE,
    persistent_failure_id varchar(36) NOT NULL REFERENCES pulse_report_notification_risk_committee_terminal_oversi_1077b8(id) ON DELETE CASCADE,
    source_rework_effectiveness_review_id varchar(36) NOT NULL REFERENCES pulse_report_notification_risk_committee_terminal_oversi_22ef0f(id) ON DELETE CASCADE,
    rework_id varchar(36) NOT NULL REFERENCES pulse_report_notification_risk_committee_terminal_oversi_8a560b(id) ON DELETE CASCADE,
    source_remediation_effectiveness_review_id varchar(36) NOT NULL REFERENCES pulse_report_notification_risk_committee_terminal_oversi_960230(id) ON DELETE CASCADE,
    oversight_remediation_id varchar(36) NOT NULL REFERENCES pulse_report_notification_risk_committee_terminal_oversi_45c1b0(id) ON DELETE CASCADE,
    oversight_case_id varchar(36) NOT NULL REFERENCES pulse_report_notification_risk_committee_terminal_oversi_1333ca(id) ON DELETE CASCADE,
    terminal_failure_id varchar(36) NOT NULL REFERENCES pulse_report_notification_risk_committee_terminal_failur_d96929(id) ON DELETE CASCADE,
    escalation_id varchar(36) NOT NULL REFERENCES pulse_report_notification_risk_committee_assurance_repea_343288(id) ON DELETE CASCADE,
    directive_id varchar(36) NOT NULL REFERENCES pulse_report_notification_risk_committee_directives(id) ON DELETE CASCADE,
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    remediation_iteration integer NOT NULL,
    recurrence_key varchar(240) NOT NULL,
    final_disposition_snapshot varchar(64) NOT NULL,
    oversight_authority_type_snapshot varchar(32) NOT NULL,
    oversight_authority_name_snapshot varchar(240) NOT NULL,
    referral_reference_snapshot varchar(240) NOT NULL,
    failed_authority_direction_snapshot varchar(64) NOT NULL,
    final_authority_disposition_snapshot varchar(64) NOT NULL,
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
    CONSTRAINT ck_pulse_terminal_oversight_authority_disposition_effect_f5fdab
        CHECK (status IN ('pending','attention_required','effective','ineffective')),
    CONSTRAINT ck_pulse_terminal_oversight_authority_disposition_effect_332258
        CHECK (remediation_iteration >= 1),
    CONSTRAINT ck_pulse_terminal_oversight_authority_disposition_effect_8d5c86
        CHECK (observation_window_days BETWEEN 1 AND 365),
    CONSTRAINT ck_pulse_terminal_oversight_authority_disposition_effect_4e367a
        CHECK (recurrence_count >= 0)
);

CREATE INDEX ix_pulse_terminal_oversight_authority_disposition_effect_6c8df0
    ON pulse_report_notification_risk_committee_terminal_oversi_37ec97(legal_entity_id);
CREATE INDEX ix_pulse_terminal_oversight_authority_disposition_effect_dad678
    ON pulse_report_notification_risk_committee_terminal_oversi_37ec97(status);
CREATE INDEX ix_pulse_terminal_oversight_authority_disposition_effect_b3f287
    ON pulse_report_notification_risk_committee_terminal_oversi_37ec97(legal_entity_id, review_due_at)
    WHERE status IN ('pending','attention_required');
CREATE INDEX ix_pulse_terminal_oversight_authority_disposition_effect_71bf0a
    ON pulse_report_notification_risk_committee_terminal_oversi_37ec97(legal_entity_id, recurrence_key);

COMMIT;
