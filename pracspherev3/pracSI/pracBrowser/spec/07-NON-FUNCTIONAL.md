# 07 - Non-Functional Requirements

| ID | Requirement | Status |
|---|---|---|
| NFR-01 | Baseline host (i5-11400F, 32 GB): 2 worker slots, each Chromium context under 600 MB RSS; 4 slots maximum. | PL |
| NFR-02 | Live view latency: a new frame within 1.5 s of an input at p95 on the LAN. | PL |
| NFR-03 | Job claim under 50 ms at p95 with 10,000 queued jobs (index on status, not_before, priority). | PL |
| NFR-04 | A step times out after 60 s (navigation) / 30 s (other actions); a whole job after 15 minutes of running time (waiting time excluded). | PL |
| NFR-05 | Evidence storage: screenshot PNG at 1280x800, HTML snapshot gzip; about 0.5 MB per step; retention default 90 days (FIL-03). | PL |
| NFR-06 | All tenant data filtered by `tenant_id` in queries; tests prove cross-tenant reads return 404. | PL |
| NFR-07 | Structured JSON logs with request id and job id; masking helpers on every log line; no field values, passwords, OTPs or tokens logged. | PL |
| NFR-08 | Alembic migrations forward-only in production; `alembic check` clean. | P (0001 platform tables; check clean) |
| NFR-09 | Worker crash safety: a killed worker leaves no job stuck (heartbeat recovery, RUN-06) and no orphan Chromium after restart (process group cleanup). | PL |
| NFR-10 | Portal friendliness: no more than one request burst per action; total actions per session per hour capped (spec 05 section 5). | PL |
| NFR-11 | Indian locale: dates `dd-mm-yyyy` in UI, FY April-March, schedules in Asia/Kolkata. | PL |
| NFR-12 | No autostart, no OS scheduled tasks; schedules run inside the worker process. Docker services use `restart: unless-stopped`. | PL |
| NFR-13 | Accessibility: live view usable by keyboard (focus on the image, typed text forwarded); WCAG 2.1 AA contrast. | PL |
| NFR-14 | Backups: nightly `pg_dump`; `STORAGE_DIR` backed up with the same retention; `SESSION_KEYS` kept outside both. | PL |
