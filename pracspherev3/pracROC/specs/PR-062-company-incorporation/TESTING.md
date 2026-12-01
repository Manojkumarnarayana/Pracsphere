# PR-062-company-incorporation — TESTING.md

## 1. Automated tests

| Suite | File | Result (2026-10-09) |
| --- | --- | --- |
| Backend API and rules (22 tests, in-memory SQLite, real app) | `backend/tests/test_incorporations.py` | Pass |
| Fixture workbook (Bolt Abacus layout, TEST values) | `backend/tests/fixtures/bolt_abacus_workbook.py` | Used by the tests; run as a script to write an `.xlsx` |
| Frontend logic (8 tests) | `frontend/src/pages/incorporation/incorporationLogic.test.ts` | Pass |
| Full backend suite | `backend/tests` | 952 passed |
| Full frontend suite | `frontend/src` | 259 passed |
| Audit rules (loop queries, route order) | `backend/tests/test_audit_rules.py`, `test_route_order.py` | Pass |

## 2. Browser acceptance run

A Playwright script drove the running app (Vite :5190, API :8010, local PostgreSQL) through every criterion in [ACCEPTANCE.md](ACCEPTANCE.md) with TEST data only (fake PAN `ZZZPT000nZ`, fake Aadhaar `99990000000n`, `@example.com` emails, `9000000000`-range mobiles, SRNs `TA…`/`TB…`/`TC…`/`TX…`, CIN `U85499TG2026PTC999999`). 14 of 14 steps passed twice. All records it created (2 entities with their cases, 4 director master rows, 6 work tasks, audit rows) were deleted afterwards. The script and screenshots lived in the session scratchpad and are not in the repository.

## 3. Manual checks still needed

- A company secretary checks every value in the parameter set and rule file and records `verified_by`.
- Upload real-size PDFs and JPEGs through the browser against MinIO.
- Role `member` with and without `incorporation.identity.view` in the RBAC screens.

Case-name opening (2026-10-09): `test_case_opens_without_a_proposed_name`, `test_proposed_name_follows_the_latest_part_a_attempt`, `test_case_name_is_the_entity_name_until_a_name_is_proposed`, `test_entity_types_come_from_the_rules_and_only_configured_ones_open`; `tests/test_incorporations.py` 27 passed.

## Related

[ACCEPTANCE.md](ACCEPTANCE.md)

_Last reviewed: 2026-10-09._
