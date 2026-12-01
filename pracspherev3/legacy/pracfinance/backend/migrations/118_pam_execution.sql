BEGIN;

-- PracAutoMate durable execution (PAM-031; PAM-AUT-08, PAM-AUT-13). Every statement is idempotent so the file can be applied twice.
-- Identifiers are at most 63 characters (checked by TT-PAM-004-01).
--
-- An execution is run by the job worker, one run at a time: the run takes a lease on the execution (who and until when) with an atomic UPDATE, so two workers handed the same
-- execution never run its steps together, and a lease left behind by a worker that was killed is taken over by the next attempt of the same job. `retries` counts how many times a
-- person sent a failed execution on again (it names the queued job, so each retry is a new run). A failed step is an exception of the new kind `automation` in the queue of PAM-017.

ALTER TABLE pam_automation_executions ADD COLUMN IF NOT EXISTS locked_by varchar(120);
ALTER TABLE pam_automation_executions ADD COLUMN IF NOT EXISTS lease_until timestamptz;
ALTER TABLE pam_automation_executions ADD COLUMN IF NOT EXISTS retries integer NOT NULL DEFAULT 0;
CREATE INDEX IF NOT EXISTS ix_pam_automation_exec_open ON pam_automation_executions (organisation_id, status) WHERE status IN ('queued', 'running', 'waiting');

ALTER TABLE pam_exceptions DROP CONSTRAINT IF EXISTS ck_pam_exceptions_kind;
ALTER TABLE pam_exceptions ADD CONSTRAINT ck_pam_exceptions_kind CHECK (kind IN ('job', 'validation', 'mapping', 'posting', 'sync', 'automation'));

COMMIT;
