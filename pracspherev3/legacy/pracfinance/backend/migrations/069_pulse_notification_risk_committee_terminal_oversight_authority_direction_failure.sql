BEGIN;

ALTER TABLE pulse_report_notification_incident_policies
    ADD COLUMN risk_committee_terminal_oversight_authority_direction_failure_ack_due_hours integer NOT NULL DEFAULT 4,
    ADD COLUMN risk_committee_terminal_oversight_authority_direction_failure_disposition_due_hours integer NOT NULL DEFAULT 24;

ALTER TABLE pulse_report_notification_incident_policies
    ADD CONSTRAINT ck_pulse_terminal_oversight_authority_direction_failure__6d2ce6
        CHECK (risk_committee_terminal_oversight_authority_direction_failure_ack_due_hours BETWEEN 1 AND 168),
    ADD CONSTRAINT ck_pulse_terminal_oversight_authority_direction_failure__bf7780
        CHECK (risk_committee_terminal_oversight_authority_direction_failure_disposition_due_hours BETWEEN 1 AND 720);

CREATE TABLE pulse_report_notification_risk_committee_terminal_oversi_eb6f9b (
    id varchar(36) PRIMARY KEY,
    source_effectiveness_review_id varchar(36) NOT NULL UNIQUE REFERENCES pulse_report_notification_risk_committee_terminal_oversi_30a0d2(id) ON DELETE CASCADE,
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
    authority_direction_snapshot varchar(64) NOT NULL,
    status varchar(20) NOT NULL DEFAULT 'open',
    reason text NOT NULL,
    acknowledgement_due_at timestamptz NOT NULL,
    acknowledged_by_user_id varchar(36) REFERENCES security_users(id),
    acknowledged_at timestamptz,
    disposition_due_at timestamptz NOT NULL,
    final_authority_disposition varchar(64),
    disposition_note text,
    disposed_by_user_id varchar(36) REFERENCES security_users(id),
    disposed_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_pulse_terminal_oversight_authority_direction_failure_status
        CHECK (status IN ('open','acknowledged','disposed')),
    CONSTRAINT ck_pulse_terminal_oversight_authority_direction_failure__ff5d0c
        CHECK (
            final_authority_disposition IS NULL OR final_authority_disposition IN (
                'commission_regulatory_enforcement',
                'order_business_activity_suspension',
                'appoint_external_control_monitor'
            )
        ),
    CONSTRAINT ck_pulse_terminal_oversight_authority_direction_failure__13f3b8
        CHECK (remediation_iteration >= 1)
);

CREATE INDEX ix_pulse_terminal_oversight_authority_direction_failure_entity
    ON pulse_report_notification_risk_committee_terminal_oversi_eb6f9b(legal_entity_id);
CREATE INDEX ix_pulse_terminal_oversight_authority_direction_failure_status
    ON pulse_report_notification_risk_committee_terminal_oversi_eb6f9b(status);
CREATE INDEX ix_pulse_terminal_oversight_authority_direction_failure_ack_due
    ON pulse_report_notification_risk_committee_terminal_oversi_eb6f9b(legal_entity_id, acknowledgement_due_at)
    WHERE status = 'open';
CREATE INDEX ix_pulse_terminal_oversight_authority_direction_failure__abbb3f
    ON pulse_report_notification_risk_committee_terminal_oversi_eb6f9b(legal_entity_id, disposition_due_at)
    WHERE status IN ('open','acknowledged');

COMMIT;
