# 08 - Acceptance Criteria

Each item maps to requirement IDs and becomes an automated test (pytest for backend, vitest or Playwright for
frontend) when built. Portal tests run against **local fake portal pages** served by the test harness, never against
real government portals. All PL unless marked.

## Scaffold (built)
0. `GET /api/manifest` returns `app_key = pracbrowser` and the eight nav entries; pacing defaults are 1-3 s and
   concurrency per session is 1 (`tests/test_scaffold.py`). B

## Jobs and runner
1. `POST /api/jobs` without `data_class` stores `personal_sensitive`; with an unknown purpose returns 422
   `invalid_purpose`. (JOB-04)
2. A service caller repeating `POST /api/jobs` with the same `Idempotency-Key` gets the same job id. (JOB-03)
3. A playbook with `mode: write` or a `kind: write` step is refused: the job is 422 `write_not_allowed` and the playbook
   is not cached. (JOB-05, PBK-02)
4. Two queued jobs on one session and two worker slots: they run one after the other, never overlapping (timestamps).
   Two jobs on two sessions run at once. (RUN-01, RUN-02)
5. A job waiting for a human blocks a second job on the same session until it closes. (spec 05 section 2)
6. Measured gaps between actions in a fake-portal run are all >= 1.0 s and <= 3.0 s by default; setting min 0.5 s is
   422 `delay_below_minimum`. (RUN-04, SET-01)
7. A navigation timeout retries with backoff and succeeds on the second attempt; a missing selector fails at once with
   the step marked failed. (RUN-05)
8. Killing the worker mid-job: after restart the job is re-queued within 2 minutes and no Chromium process is left.
   (RUN-06, NFR-09)
9. The browser launch arguments contain no proxy, no stealth plugin and the default user agent. (RUN-07)

## Steps and evidence
10. Every executed step has a screenshot and an HTML snapshot; in the snapshot, password and OTP inputs have no value.
    (STP-02, SES-03)
11. The detail screen shows "3 / 5 done" with three green ticks; a manager marks step 5 done with a note while step 4
    is failed, and the job shows 4 / 5. (STP-01, STP-03)
12. A download step cannot be marked done without a file. (STP-03)

## Sessions and human steps
13. Creating a session: the fake portal's login page appears in the live view; typed password reaches the page, is not
    in any log line, audit row or DB column; after sign-in the session is `active` and the DB holds only ciphertext.
    (SES-02, SES-03)
14. Rotating `SESSION_KEYS` (new key first) and running the re-encrypt command leaves every session usable. (SES-07)
15. A fake-portal captcha appears mid-job: the job becomes `waiting_for_human` with reason `captcha`; typing the text in
    the live view and pressing Continue finishes the job. No code path reads the captcha image. (HUM-01..03)
16. Session expiry: the fake portal drops the cookie; the next job waits with `session_expired`, the session is
    `expired`; Re-sign in restores it and the job continues. (RUN-08, SES-05)
17. Revoking a session deletes its ciphertext; queued jobs on it wait with `session_revoked`. (SES-04)
18. A viewer cannot open the live view (403); a member cannot drive another member's job (403). (HUM-05)

## Schedules, files, integrations
19. A daily schedule at 07:00 IST creates its jobs once; with the worker stopped over two slots, it runs once at start.
    (SCH-01, SCH-02)
20. "Every 2 hours" is refused with `rule_too_frequent`. (SCH-01)
21. A done job posts `job.done` to the caller once; a 500 from the caller is retried from the outbox with the same
    `event_id`. (INT-01)
22. A `pii:` PAN token is revealed only at the fill step and never appears in `jobs.params`, logs or snapshots.
    (INT-02, SEC-02)
23. Files past retention are purged; the job keeps sha256 and metadata. (FIL-03)
24. Navigation to a host not in the playbook's `hosts` is blocked. (SEC-01)
25. Every state change in this list writes an audit row and an outbox event. (AUD-01)
