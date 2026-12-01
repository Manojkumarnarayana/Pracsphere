# PR-066-incorporation-data-gaps — TESTING.md

## 1. Automated tests

| Suite | File | Result (2026-10-27) |
| --- | --- | --- |
| Route table: company-list aliases, workspace precedence (item 8) | `frontend/src/app/routes.test.tsx` | 12 passed |
| Classification helper (item 2) | `frontend/src/pages/entities/components/classification.test.ts` | 3 passed |
| Edit Company Master opens with entity values and saves classification on the entity (item 2) | `frontend/src/pages/entities/CompanyMasterPage.test.tsx` | 2 passed |
| PATCH / profile PUT / ACCEPT_MCA keep entity and profile equal; comparison precedence; `company_subtype`; 0069 backfill, conflicts, idempotence and undo on SQLite (item 2) | `backend/tests/test_entity_classification.py` | 10 passed |
| Office service through the API: create, change (period closed day before), no-op resave, earlier date refused, same-day correction, corporate office, PATCH, `is_primary` per type, tenant / admin checks, generators with district; `pick_address` / `format_address`; 0070 backfill and undo (item 1) | `backend/tests/test_entity_office.py` | 13 passed |
| Incorporation conversion writes the first registered office with INC-32 period and history (item 1) | `backend/tests/test_incorporations.py` | passed |
| Office helpers: format with district, current pick, payload, change detection (item 1) | `frontend/src/pages/entities/components/officeAddress.test.ts` | 4 passed |
| Edit Company Master offices: opens with current office, saves a change via PUT offices, no call when unchanged, partial office asks for the rest, first office defaults to incorporation date, PIN mismatch warning; Office History table (item 1) | `frontend/src/pages/entities/CompanyMasterPage.test.tsx` | 7 passed (5 new) |
| Overview Registration card shows the registered office (item 1) | `frontend/src/pages/entities/EntityDetailsPage.test.tsx` | 2 passed |
| CIN decoder (all parts, TS / TG, listed, OPC flag, eight other ownership codes, invalid / unknown / future year, split UTs, data-file class rule); ROC master (spellings, ambiguous names, state defaults, 31 offices, loader refuses a shared alias, fail-soft validator, settings schema); migration alias table equals the data file; endpoints; Add Entity in one transaction (office, history, period, profile flag and copies), nothing saved on 409 / 422; PATCH alias normalisation; 0071 normalise, log, idempotence and undo on SQLite (item 3) | `backend/tests/test_cin_decoder_roc_master.py` | 35 passed |
| ROC options, legacy value, state default (item 3) | `frontend/src/components/company/rocOffices.test.ts` | 3 passed |
| CIN prefill: fill empty, offer differences, flags, summary (item 3) | `frontend/src/pages/entities/components/cinPrefill.test.ts` | 4 passed |
| Add Entity: CIN fills empty fields and ROC / office state, full payload with office and contact; typed value offered not overwritten; no office when none typed; derived registration number duplicate error (item 3) | `frontend/src/pages/entities/AddEntityPage.test.tsx` | 4 passed |
| Edit Company Master ROC: legacy value shown; CIN suggestion used and saved (item 3) | `frontend/src/pages/entities/CompanyMasterPage.test.tsx` | 9 passed (2 new) |
| Form catalogue: INC-9, SH-7, MGT-14, AOC-4, MGT-7A, PAS-3 listed with no form import; code-number order; tenant master wins, other tenants hidden; empty placeholders skipped, nothing written; rule-name parsing; Docker image ships both folders (item 7) | `backend/tests/test_form_catalogue.py` | 9 passed |
| `SelectWithOther`: pick then type never appends, "Other…" text box, older free text shown and edited, case-insensitive match not rewritten (item 7) | `frontend/src/components/ui/SelectWithOther.test.tsx` | 6 passed |
| Upload dialog: two files one request each with the same details, failure listed and retried, closes with both documents and no navigation; single file name; over-limit file refused; Related Form options; defaults shown as listed choices (item 7) | `frontend/src/pages/documents/components/UploadDocumentModal.test.tsx` | 5 passed |
| Form-code option labels (item 7) | `frontend/src/hooks/useFormCodeOptions.test.ts` | 2 passed |
| Rule (PAN / name normalisation, labels), auto-link both ways, same-PAN different-name offered then linked / unlinked explicitly, link on a later name / PAN edit, contradicting PAN unlinks, explicit-link conflicts and admin check, duplicates offered, unique index; Overview merged cards ("Managing Director · Promoter, 51%"), PAN+name fallback merge, `din_missing` (KMP excluded), counts; `open_issues` (DIN, DATA_CONFIRMATION open only, other company / ceased ignored) clearing after a DIN is saved; DIN optional; 0072 backfill rule, ambiguity and idempotence on SQLite (item 5) | `backend/tests/test_person_link_open_issues.py` | 14 passed |
| Preview writes nothing; record writes transaction, membership (folio, member since, Promoter), holding distinctive range, history, MGT-1 register + entries sourced from the transactions, capital history, folio and certificate-numbering masters; second run changes nothing; existing-holdings mode reuses holdings, continues a set series and refuses mismatched / missing holdings; validation errors write nothing (403 for members); flush-only service reuses people by PAN and links a director; needs profile and incorporation date; folio reuse and clash; promoter codes / labels; Add Shareholder first membership; membership PATCH (mapped, 422, 403, 404, audited); old free text still readable (item 4) | `backend/tests/test_subscriber_allotment.py` | 10 passed |
| Promoter mapping, labels and shareholding pattern (100% for two promoter subscribers); `ISSUE_TYPES` includes the subscribers' allotment and PAS-3 does not; CSV promoter column; dialog helpers; dialog previews, reorders and records with `use_existing_holdings`, checks lines before calling; shareholder details saves old free text as its controlled value (item 4) | `promoter.test.ts`, `capitalTypes.test.ts`, `capitalSetup.test.ts`, `subscriberAllotment.test.ts`, `SubscriberAllotmentModal.test.tsx`, `ShareholderDetailsPage.test.tsx` | 18 passed |
| Overview unit test updated for the new queries and `open_issues` (item 5) | `backend/tests/test_clients_workspace.py` | passed |
| DIN rule: blank DIN, director vs KMP, active vs ended appointments (item 5) | `frontend/src/pages/directors/components/directorHelpers.test.ts` | 2 passed |
| Open issues list: overdue first, then DIN and confirmations, with links (item 5) | `frontend/src/pages/entities/components/OpenIssuesDrawer.test.ts` | 2 passed |
| Person link panel: linked record link, possible match linked via PUT, nothing when no candidate, after-save message (item 5) | `frontend/src/pages/directors/components/PersonLinkPanel.test.tsx` | 4 passed |
| Overview: one card with every role and the DIN badge; Open Issues count, hint and drawer (item 5) | `frontend/src/pages/entities/EntityDetailsPage.test.tsx` | 4 passed (2 new) |
| Parsers on synthetic PDFs (type from text, COI date in words, address split, e-PAN, DIN letter, e-MOA objects / capital (both layouts) / subscribers / witness, e-AOA, Udyam); API: analyse tags files and saves nothing, every value has its source page, excerpts carry no PAN; apply creates the company, office, capital, allotment 1-5100 / 5101-10000, directors (DIN from the letter, other blank with a DIN_MISSING open issue), person links, INC-32 / 33 / 34 filings, document links; re-apply and re-import change nothing (copies archived); field-by-field decisions on an existing company with history; corrections validated; promoter choice; duplicate company offered and targeted; unknown / unreadable files and Udyam; e-PAN mismatch; 403 for members (item 6) | `backend/tests/test_incorporation_import.py` | 25 passed |
| Review model (groups, outcome tags, formatting, counts, page URL, workspace scoping); review page (values, source, apply blocked until decided, accept, correct, duplicate offer); entry button (multi-file INCORPORATION upload, import call, review route) (item 6) | `frontend/src/pages/incorporation-import/*.test.ts(x)` | 11 passed |
| Final-acceptance fixes: Overview sub-category row; e-MOA city printed twice dropped from the address line; values equal to the record counted as already recorded (SKIP) | `EntityDetailsPage.test.tsx`, `test_incorporation_import.py` | 5 passed; 26 passed |
| Full backend suite | `backend/tests` | 1248 passed; 1249 passed after the final-acceptance fixes |
| Full frontend suite | `frontend/src` | 430 passed; 431 passed after the final-acceptance fixes (`--maxWorkers=2`; with the default workers 4 heavy page tests, also on the unchanged code, hit the 5 s timeout on the loaded machine) |
| Frontend type-check and build | `pnpm build` (`tsc -b && vite build`) | Pass (also after the final-acceptance fixes) |

Commands:

```bash
cd backend && python -m pytest -q -p no:cacheprovider
cd frontend && pnpm -s vitest run && pnpm build
```

## 2. Migration check

See [MIGRATION.md](MIGRATION.md) sections 2, 5, 7, 9 and 11: upgrade, downgrade and re-upgrade of 0069, 0070, 0071,
0072 and 0073 on a throwaway Postgres database with seeded rows.

## 3. Final acceptance run (2026-10-27)

Worktree `feat/pracroc-gapfix1`, throwaway database `pracroc_gapfix_check` on the Docker Postgres (127.0.0.1:6101),
throwaway MinIO bucket `pracroc-gapfix-check`, backend on 127.0.0.1:8029 (`AUTH_MODE=local`, a throwaway admin and
tenant made with `scripts/create_admin.py` / `create_tenant.py`), Vite dev server on 127.0.0.1:5129 proxying `/api/v1`
to it. Playwright from the frontend's `@playwright/test` with `ms-playwright/chromium-1234`. The live database, bucket,
containers and roc.db2.in were not touched. The database and bucket were deleted afterwards.

**Suites before the run:** backend 1248 passed, frontend 430 passed (`--maxWorkers=2`), `pnpm build` passed.

**Migrations:** `alembic upgrade 0068_user_pracauth_link` from an empty database; seeded one tenant, four companies
(profile-only classification, a conflicting class, entity-only values, nothing), two ROC values (`RoC-Hyderabad`,
`ROC Mumbai`) and one registered address; `upgrade head` gave 4 values copied and 1 conflict logged (0069), 1 open
office-history row (0070), `RoC-Hyderabad` to `ROC Hyderabad` and `0071 unmatched: 'ROC Mumbai'` (0071), 0 links
(0072), 0073 applied; `downgrade 0068_user_pracauth_link` put every seeded value back as seeded (copied values,
history rows, office-history row and normalised ROC undone); `upgrade head` again gave the same result. The integrity
audit (`scripts/audit/database_integrity_audit.py`, static) reports head `0073_incorporation_document_import` and no
finding for 0069-0073; its three HIGH findings are the existing raw-SQL `op.execute` in 0057, 0060 and 0064 (reports
restored with git).

**Browser run, synthetic set** (`tests/fixtures/incorporation_documents.py`, six PDFs; screenshots kept outside the
repository, in the session scratchpad folder `acceptance/`):

| Check | Result | Screenshot / evidence |
| --- | --- | --- |
| Add Entity, Create from Incorporation Documents: one dialog, six files listed, one upload, review opens | Pass | `a1-02-upload-dialog`, `a1-03-review` |
| Review: every value found has a source document and page (54 fields; the three without a page are the two promoter defaults and the blank DIN); the source drawer shows the page and the text read | Pass | `a2-review-full`, `a2-source-drawer` |
| Nothing saved before apply (entity count 0 before and after the analysis) | Pass | API count |
| Apply: company, office, capital, 2 allotments, 2 directors, INC-32/33/34, 6 documents linked | Pass | `a3-01-confirm`, API result |
| Overview equals Company Master for category, class, sub-category and registered office | Pass after fix 1 | `b1-overview`, `b2-company-master`, `c1-open-issues-drawer` |
| Recent Allotments and MGT-1: both Subscribers to Memorandum lines, 15 Sep 2026, folios 001 / 002, 1-5100 and 5101-10000 | Pass | `b5-share-capital-dashboard`, `b6-mgt1`, DOM text |
| Promoter holding 100% (Capital Summary, Shareholding Pattern, MGT-1) | Pass | `b5-share-capital-dashboard`, `b6-mgt1` |
| Director without DIN saved blank, "DIN not recorded" badge, one `DIN_MISSING` open issue; DIN from the letter for the other | Pass | `b3-directors`, `c1-open-issues-drawer` |
| One Key People card per person: "Director, Promoter, 51%" / "Director, Promoter, 49%" | Pass | `b1-overview`, overview API |
| Re-apply the same import; re-import the same six files from Company Master and apply | Pass: row counts and `updated_at` of every company table unchanged (only sessions / UI preferences) | `d1-reimport-review`, `d2-applied` |
| Import into the company with TAN and NIC changed: 3 values "Differs: decide", apply blocked until decided; TAN accepted (restored), NIC rejected (kept), address accepted | Pass | `d3-different-review`, `d4-decided` |
| Upload dialog (Documents): two files, both saved with the same type and form; Related Form lists INC-9, SH-7, MGT-14, AOC-4, MGT-7A, PAS-3; typing after a pick searches and never appends; "Other..." shows a text box | Pass | `e1-related-form-typing`, `e1-upload-filled` |
| `#companies` and `#company` open the entity list | Pass | `b7-companies`, `b8-company` (URL `#entities`) |
| Add Entity CIN prefill (`U74999KA2020PTC012345`: ROC Bangalore, category, class, sub-category, listing, NIC, state, registration number) | Pass | `f1-add-entity-cin-prefill` |
| ROC selects: Add Entity, Edit Company Master, MCA / ROC settings, incorporation Company tab (search "Chennai") | Pass | `f1-settings-roc-open`, `f1-edit-company-master`, `h1-incorporation-roc` |
| Edit Company Master: office blocks; registered office change with effective date, INC-22 and SRN closes the previous period on 30 Sep 2026, opens the new one, writes a master-history row | Pass | `f1-edit-company-master`, `f2-after-office-change` |
| Share Capital Setup on an ACTIVE profile with two holdings created by API: "Record Subscribers' Allotment" offered, preview SH/001 1-6000 and SH/002 6001-10000, recorded, offer gone | Pass | `g1-setup-active`, `g1-preview`, `g1-recorded` |
| Shareholder membership Edit: promoter status opens as "Promoter", options Promoter / Promoter group / Non-promoter, saved `NON_PROMOTER` | Pass | `g2-promoter-edit`, `g2-promoter-saved` |
| SelectWithOther spot checks: Add Director Designation, Add Compliance Compliance Type and Form / Regulation, meeting Record Resolution Form to file (MGT-14) | Pass: the pick is kept, typing never appends | `h1-Director-Designation-open`, `h1-add-compliance`, `h2-meeting-form-to-file` |

**Real FITVERA PDFs** (five files, same throwaway app, asserted only through API and DOM checks that print field names,
counts and booleans; no screenshots, no values recorded): the five documents recognised as COI, DIN letter, e-MOA,
e-AOA and e-PAN; the e-AOA subscribers match the e-MOA; 53 fields, 52 found, the only one not found is the DIN of the
director the DIN letter does not name; every found value has a source page except the two promoter defaults; no
duplicate company; nothing saved before apply. Apply created the company with its office, 2 allotments, 2 directors,
INC-32/33/34 and 5 linked documents. Distinctive numbers equal 1-5100 and 5101-10000, folios set, member-since equals
the incorporation date; Recent Allotments shows both lines with those ranges dated the incorporation date; MGT-1 has
both rows; promoter holding 100.00%; one director with DIN missing and one `DIN_MISSING` open issue; two Key People
cards, each with Director and Promoter roles, percentages summing to 100; Overview category / class, sub-category and
registered office equal Company Master; the subscriber address lines do not repeat the city. Re-apply, and a
re-import of the same five files (48 SAME, 0 to decide, 5 documents flagged as already stored), changed no company row.

**Bugs found and fixed in this run** (commits on `feat/pracroc-gapfix1`):

1. The Overview Registration card had no sub-category, so A2 could not hold. Added the row (entity value, profile
   fallback), shown as Company Master shows it.
2. The e-MOA subscriber layout can print the city at the end of the street lines and again before "India"; the
   address split kept the first copy in line 1 (`... SAMPLE NAGAR Hyderabad, Hyderabad, Telangana`). The trailing copy
   is now dropped. (In the real FITVERA layout that word is a locality, not the city, so it was not affected.)
3. Values equal to the record were reported as "Keeps current" and counted under "Kept as recorded"; "Already
   recorded" was always 0 because `outcome()` returned before its SAME branch. They are now SKIP, "Already recorded".
   Display only; apply was already correct.

**Observations, not changed:** paid-up capital stays blank after the subscribers' allotment (the documents state the
subscription, not the payment), so Capital Overview shows Paid-Up "-" and the class chart 0 until a person records
it. Inside a company workspace, Add Director opens with the appointment company empty. Recent Allotments is narrow
at 1440 px and cuts the distinctive-numbers column (it scrolls).

## 4. Still required

- A person compares the FITVERA values with the documents (the run checked structure, counts and ranges, not the
  values) and signs off [ACCEPTANCE.md](ACCEPTANCE.md).
- Not every screen touched by the item 7 AutoComplete sweep was opened one by one; the spot checks above, the
  type-check and the shared component tests cover the rest.

## Related

[ACCEPTANCE.md](ACCEPTANCE.md)

_Last reviewed: 2026-10-27._
