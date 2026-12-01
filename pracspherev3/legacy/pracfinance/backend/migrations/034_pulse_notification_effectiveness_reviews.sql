BEGIN;

ALTER TABLE pulse_report_notification_incident_policies
    ADD COLUMN effectiveness_review_days integer NOT NULL DEFAULT 30;

ALTER TABLE pulse_report_notification_incident_policies
    ADD CONSTRAINT ck_pulse_notification_incident_policy_effectiveness_review_days
    CHECK (effectiveness_review_days BETWEEN 1 AND 365);

CREATE TABLE pulse_report_notification_corrective_action_effectivenes_83236f (
    id varchar(36) PRIMARY KEY,
    action_id varchar(36) NOT NULL UNIQUE REFERENCES pulse_report_notification_corrective_actions(id) ON DELETE CASCADE,
    incident_id varchar(36) NOT NULL REFERENCES pulse_report_notification_incidents(id) ON DELETE CASCADE,
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    recurrence_key varchar(500) NOT NULL,
    status varchar(30) NOT NULL DEFAULT 'pending',
    review_due_at timestamptz NOT NULL,
    observation_window_days integer NOT NULL DEFAULT 30,
    recurrence_count integer NOT NULL DEFAULT 0,
    recurrence_incident_ids_json jsonb NOT NULL DEFAULT '[]'::jsonb,
    first_recurrence_at timestamptz,
    last_recurrence_at timestamptz,
    review_note text,
    reviewed_by_user_id varchar(36) REFERENCES security_users(id),
    reviewed_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CHECK (status IN ('pending','attention_required','effective','ineffective')),
    CHECK (observation_window_days BETWEEN 1 AND 365),
    CHECK (recurrence_count >= 0)
);

CREATE INDEX ix_pulse_effectiveness_reviews_entity_status
    ON pulse_report_notification_corrective_action_effectivenes_83236f(legal_entity_id, status);
CREATE INDEX ix_pulse_effectiveness_reviews_due
    ON pulse_report_notification_corrective_action_effectivenes_83236f(legal_entity_id, review_due_at)
    WHERE status IN ('pending','attention_required');
CREATE INDEX ix_pulse_effectiveness_reviews_recurrence_key
    ON pulse_report_notification_corrective_action_effectivenes_83236f(legal_entity_id, recurrence_key);

COMMIT;
