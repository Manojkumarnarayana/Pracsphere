BEGIN;

ALTER TABLE pulse_report_notification_incident_policies
    ADD COLUMN risk_committee_structural_rework_due_days integer NOT NULL DEFAULT 14,
    ADD COLUMN risk_committee_structural_rework_approval_due_hours integer NOT NULL DEFAULT 48,
    ADD COLUMN risk_committee_structural_rework_effectiveness_review_days integer NOT NULL DEFAULT 30;

ALTER TABLE pulse_report_notification_incident_policies
    ADD CONSTRAINT ck_pulse_structural_rework_due_days
        CHECK (risk_committee_structural_rework_due_days BETWEEN 1 AND 90),
    ADD CONSTRAINT ck_pulse_structural_rework_approval_hours
        CHECK (risk_committee_structural_rework_approval_due_hours BETWEEN 1 AND 168),
    ADD CONSTRAINT ck_pulse_structural_rework_effectiveness_days
        CHECK (risk_committee_structural_rework_effectiveness_review_days BETWEEN 1 AND 365);

CREATE TABLE pulse_report_notification_risk_committee_structural_reworks (
    id varchar(36) PRIMARY KEY,
    source_effectiveness_review_id varchar(36) NOT NULL UNIQUE REFERENCES pulse_report_notification_risk_committee_structural_effe_c862a2(id) ON DELETE CASCADE,
    structural_remediation_id varchar(36) NOT NULL REFERENCES pulse_report_notification_risk_committee_structural_reme_1d3bf4(id) ON DELETE CASCADE,
    escalation_id varchar(36) NOT NULL REFERENCES pulse_report_notification_risk_committee_assurance_repea_343288(id) ON DELETE CASCADE,
    directive_id varchar(36) NOT NULL REFERENCES pulse_report_notification_risk_committee_directives(id) ON DELETE CASCADE,
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    remediation_iteration integer NOT NULL,
    status varchar(20) NOT NULL DEFAULT 'required',
    reason text NOT NULL,
    root_cause_revision text,
    systemic_impact_revision text,
    corrective_actions_json jsonb NOT NULL DEFAULT '[]'::jsonb,
    preventive_controls_json jsonb NOT NULL DEFAULT '[]'::jsonb,
    success_metrics_json jsonb NOT NULL DEFAULT '[]'::jsonb,
    owner_user_id varchar(36) REFERENCES security_users(id),
    due_at timestamptz NOT NULL,
    approval_due_at timestamptz NOT NULL,
    planned_by_user_id varchar(36) REFERENCES security_users(id),
    planned_at timestamptz,
    approved_by_user_id varchar(36) REFERENCES security_users(id),
    approved_at timestamptz,
    approval_note text,
    completion_note text,
    completed_by_user_id varchar(36) REFERENCES security_users(id),
    completed_at timestamptz,
    verification_note text,
    verified_by_user_id varchar(36) REFERENCES security_users(id),
    verified_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_pulse_structural_rework_status
        CHECK (status IN ('required','planned','approved','completed','verified')),
    CONSTRAINT ck_pulse_structural_rework_iteration CHECK (remediation_iteration >= 1)
);

CREATE INDEX ix_pulse_structural_rework_entity
    ON pulse_report_notification_risk_committee_structural_reworks(legal_entity_id);
CREATE INDEX ix_pulse_structural_rework_status
    ON pulse_report_notification_risk_committee_structural_reworks(status);
CREATE INDEX ix_pulse_structural_rework_due
    ON pulse_report_notification_risk_committee_structural_reworks(legal_entity_id, due_at)
    WHERE status IN ('required','planned','approved','completed');

CREATE TABLE pulse_report_notification_risk_committee_structural_rewo_2a2ee3 (
    id varchar(36) PRIMARY KEY,
    structural_rework_id varchar(36) NOT NULL UNIQUE REFERENCES pulse_report_notification_risk_committee_structural_reworks(id) ON DELETE CASCADE,
    source_effectiveness_review_id varchar(36) NOT NULL REFERENCES pulse_report_notification_risk_committee_structural_effe_c862a2(id) ON DELETE CASCADE,
    structural_remediation_id varchar(36) NOT NULL REFERENCES pulse_report_notification_risk_committee_structural_reme_1d3bf4(id) ON DELETE CASCADE,
    escalation_id varchar(36) NOT NULL REFERENCES pulse_report_notification_risk_committee_assurance_repea_343288(id) ON DELETE CASCADE,
    directive_id varchar(36) NOT NULL REFERENCES pulse_report_notification_risk_committee_directives(id) ON DELETE CASCADE,
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    remediation_iteration integer NOT NULL,
    recurrence_key varchar(240) NOT NULL,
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
    CONSTRAINT ck_pulse_structural_rework_effectiveness_status
        CHECK (status IN ('pending','attention_required','effective','ineffective')),
    CONSTRAINT ck_pulse_structural_rework_effectiveness_iteration CHECK (remediation_iteration >= 1),
    CONSTRAINT ck_pulse_structural_rework_effectiveness_window CHECK (observation_window_days BETWEEN 1 AND 365),
    CONSTRAINT ck_pulse_structural_rework_effectiveness_recurrence CHECK (recurrence_count >= 0)
);

CREATE INDEX ix_pulse_structural_rework_effectiveness_entity
    ON pulse_report_notification_risk_committee_structural_rewo_2a2ee3(legal_entity_id);
CREATE INDEX ix_pulse_structural_rework_effectiveness_status
    ON pulse_report_notification_risk_committee_structural_rewo_2a2ee3(status);
CREATE INDEX ix_pulse_structural_rework_effectiveness_due
    ON pulse_report_notification_risk_committee_structural_rewo_2a2ee3(legal_entity_id, review_due_at)
    WHERE status IN ('pending','attention_required');

COMMIT;
