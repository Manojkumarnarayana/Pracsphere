BEGIN;

ALTER TABLE pulse_report_notification_incident_policies
    ADD COLUMN risk_committee_review_due_hours integer NOT NULL DEFAULT 24;

ALTER TABLE pulse_report_notification_incident_policies
    ADD CONSTRAINT ck_pulse_notification_incident_policy_risk_committee_due
        CHECK (risk_committee_review_due_hours BETWEEN 1 AND 168);

CREATE TABLE pulse_report_notification_risk_committee_referrals (
    id varchar(36) PRIMARY KEY,
    escalation_id varchar(36) NOT NULL UNIQUE REFERENCES pulse_report_notification_risk_appetite_remediation_escalations(id) ON DELETE CASCADE,
    action_plan_id varchar(36) NOT NULL REFERENCES pulse_report_notification_risk_appetite_action_plans(id) ON DELETE CASCADE,
    breach_id varchar(36) NOT NULL REFERENCES pulse_report_notification_risk_appetite_breaches(id) ON DELETE CASCADE,
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    severity_snapshot varchar(20) NOT NULL,
    trigger_type varchar(40) NOT NULL,
    status varchar(20) NOT NULL DEFAULT 'open',
    referred_at timestamptz NOT NULL DEFAULT now(),
    decision_due_at timestamptz NOT NULL,
    acknowledged_by_user_id varchar(36) REFERENCES security_users(id),
    acknowledged_at timestamptz,
    decision varchar(30),
    decision_note text,
    decided_by_user_id varchar(36) REFERENCES security_users(id),
    decided_at timestamptz,
    resolved_at timestamptz,
    resolution_note text,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_pulse_notification_risk_committee_referral_severity
        CHECK (severity_snapshot IN ('high','critical')),
    CONSTRAINT ck_pulse_notification_risk_committee_referral_trigger
        CHECK (trigger_type IN ('executive_review_overdue','executive_accelerate')),
    CONSTRAINT ck_pulse_notification_risk_committee_referral_status
        CHECK (status IN ('open','acknowledged','decided','resolved')),
    CONSTRAINT ck_pulse_notification_risk_committee_referral_decision
        CHECK (decision IS NULL OR decision IN ('mandate_acceleration','require_replan','continue_monitoring'))
);

CREATE INDEX ix_pulse_notification_risk_committee_referrals_entity
    ON pulse_report_notification_risk_committee_referrals(legal_entity_id);
CREATE INDEX ix_pulse_notification_risk_committee_referrals_status
    ON pulse_report_notification_risk_committee_referrals(status);
CREATE INDEX ix_pulse_notification_risk_committee_referrals_due
    ON pulse_report_notification_risk_committee_referrals(legal_entity_id, decision_due_at)
    WHERE status IN ('open','acknowledged');
CREATE INDEX ix_pulse_notification_risk_committee_referrals_plan
    ON pulse_report_notification_risk_committee_referrals(action_plan_id);
CREATE INDEX ix_pulse_notification_risk_committee_referrals_breach
    ON pulse_report_notification_risk_committee_referrals(breach_id);

COMMIT;
