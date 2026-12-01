BEGIN;

ALTER TABLE pulse_report_notification_risk_committee_terminal_oversi_1333ca
    ADD COLUMN terminal_disposition_status varchar(24),
    ADD COLUMN terminal_disposition varchar(40),
    ADD COLUMN terminal_disposition_reference varchar(500),
    ADD COLUMN terminal_disposition_note text,
    ADD COLUMN terminal_disposition_proposed_by_user_id varchar(36) REFERENCES security_users(id),
    ADD COLUMN terminal_disposition_proposed_at timestamptz,
    ADD COLUMN terminal_disposition_approval_note text,
    ADD COLUMN terminal_disposition_approved_by_user_id varchar(36) REFERENCES security_users(id),
    ADD COLUMN terminal_disposition_approved_at timestamptz;

ALTER TABLE pulse_report_notification_risk_committee_terminal_oversi_1333ca
    ADD CONSTRAINT ck_pulse_terminal_disposition_status
        CHECK (
            terminal_disposition_status IS NULL
            OR terminal_disposition_status IN ('pending_approval', 'approved')
        ),
    ADD CONSTRAINT ck_pulse_terminal_disposition
        CHECK (
            terminal_disposition IS NULL
            OR terminal_disposition IN ('residual_risk_accepted', 'referred_to_regulator')
        ),
    ADD CONSTRAINT ck_pulse_terminal_disposition_two_person
        CHECK (
            terminal_disposition_approved_by_user_id IS NULL
            OR terminal_disposition_proposed_by_user_id IS NULL
            OR terminal_disposition_approved_by_user_id <> terminal_disposition_proposed_by_user_id
        );

CREATE INDEX ix_pulse_terminal_disposition_status
    ON pulse_report_notification_risk_committee_terminal_oversi_1333ca (terminal_disposition_status);

COMMIT;
