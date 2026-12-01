# PAM-005 Dashboard and processing metrics

Status: **Done** 2026-10-10 · Part 03 · Requirements: PAM-OVW-01..06, PAM-PRF-01, PAM-UIX-03, PAM-API-02 (unknown filters) · Decisions applied: D2, D3

## Endpoint
`GET /api/v1/automate/overview` (permission `automate.view`, company and financial year mandatory through `FinancialScope`). Query: `date_from`, `date_to` (inclusive India dates), `status` (a document processing status), `granularity` (`day` or `week`). Anything else is `422 validation_failed`; an inverted range, an unknown status and an unknown granularity are 422 too.

Response: `scope`, `has_data`, `metrics[]` (10 metrics: key, label, `value`, `available`, `source_batch`, `note`), `document_status`, `jobs`, `trend[]`, `recent_activity[]`, `generated_at`.

## Rules (all in `overview_logic.py`, pure and unit-tested)
- **A metric exists only if its source exists.** The registry maps each metric to a source and each source to the batch that delivers it. `LIVE_SOURCES` lists the sources whose batch is Done: today `exceptions`, `jobs`, `activity`. An unavailable metric serialises as `value: null`, `available: false`, `source_batch: "PAM-0NN"`; the page renders "—" and "Not yet available — PAM-0NN". It is never 0, even if a caller supplied 0 or rows exist in a table (unit-tested). A source cannot be switched on without code behind it (`IMPLEMENTED_SOURCES`).
- **Documents were not a source until PAM-006 (updated 2026-10-10: `documents` is now in `LIVE_SOURCES`; `extraction` and `verification` stay out until PAM-008 and PAM-010).** Original rule, kept for the record: `documents` stays out of `LIVE_SOURCES` until PAM-006 is Done, although the tables exist since PAM-004: rows planted in `documents` do not light up the metrics (tested). The technical tests enable the source through the `get_live_sources` dependency override to prove the aggregation, the filters and the performance budget against the real schema.
- **Status buckets:** processed = extracted + verified; awaiting verification = extracted; in progress = queued + extracting; needs attention = failed + unavailable; uploaded = all seven statuses. An unknown status raises rather than being dropped.
- **India time.** `date_to` includes the whole India day: the window is the half-open UTC interval `[date_from 00:00 IST, date_to + 1 day 00:00 IST)`. Day buckets are India dates; week buckets start on Monday (PostgreSQL `date_trunc('week')` and ISO agree). A document uploaded at 23:59:59 IST on 30 April counts on the 30th; at 00:00:00 IST on 1 May it counts on the 1st; 1 April 00:00 IST is 31 March 18:30 UTC. Empty buckets between the first and last upload are real zeros; at most 400 points (the latest) are returned.
- **Scope in SQL.** Documents: organisation, company and the document's own `financial_year` column (a late upload of an earlier year's invoice still belongs to that year; the date filter applies only when the user supplies one). Jobs, exceptions and recent activity have no financial-year column, so they use the user's date range or, by default, the year's 1 April to 31 March; organisation-level rows (no company) of the same organisation are included.
- **Empty state.** `has_data` is false when no live source holds a record for the scope. The page then shows "No activity yet for this company and year" and lists the metrics waiting for a source, instead of a grid of zeros.
- **Recent activity** reads only domain events (`audit_events` rows flagged `domain_event` by `record_audit`), not the request-level rows the authorization middleware writes. Migration `097_pam_overview_indexes.sql` adds a partial index for it and a covering index for the document counts.

## Performance (PAM-OVW-06, PAM-PRF-01)
With 10,000 seeded documents for one company (statuses cycling, uploads spread over 180 days) the endpoint answered 40 requests (four filter shapes, in process through the full middleware stack, warm) with **p50 40.7 ms, p95 66.7 ms, max 68.5 ms** against a 500 ms budget. In-process ASGI excludes network and browser time; it does include authorization and audit middleware and every SQL query.

## Page (`src/modules/overview`)
Filter bar (from, to, document status, trend by, clear), key-figure cards, a trend chart (SVG bars from the server's buckets with a "show as a table" fallback), background-jobs table, recent activity, an "Updated … IST" stamp, plus loading, error-with-retry, no-access and empty states. The document-status filter is disabled, with the reason, while documents are not a source (a control that does nothing would be a fake control). Moving one end of the date range past the other drags the other end along, because the first functional run showed the browser sending an inverted range and receiving 422. The query key contains `scopeKey` (user, organisation, company, financial year) and the filters, so switching company or year fetches that scope's figures.

## Decided autonomously, review in the morning
1. **`has_data` ignores unavailable sources.** An empty company still gets "open exceptions 0"/"jobs 0" from live sources internally, but the page shows the empty state rather than zeros (PAM-OVW-04).
2. **Date defaults** for sources without a financial-year column (see Rules). A different reading, "the whole history", was rejected because the selector says FY.
3. **Trend placement and unit labels.** When documents are not a source the trend panel says "Not yet available — PAM-006" instead of an empty chart.
4. **A real mutating action feeds Recent activity:** only `automate.job.cancel` exists today, so the feed is short; later batches add events through the same writer.
5. **Seed data for the functional case** lives in `e2e_seed.py` with fixed India-time timestamps so the figures never depend on the run date.

## Tests
UT-PAM-005-01 (aggregation math and date edges), -11 (null with batch), -12 (India buckets), -13 (page, metric card, filter bar, trend chart: vitest); TT-PAM-005-01 (10,000-document performance smoke), -11 (seeded scenario, null metrics, default sources, filters, 422s, FY/company/tenant re-scoping, 400/403, jobs, exceptions and activity), -12 (empty state); FT-PAM-005-01 (three Playwright specs).
