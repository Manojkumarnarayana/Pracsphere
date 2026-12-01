# PR-058-frontend-ux-accessibility — DATABASE.md

## 1. Purpose

State the database footprint of PR-058 and describe what the audit inspects in place of a schema. PR-058 creates no table, alters no column, adds no index and has no Alembic revision. Its only persisted output is two files under `docs/audits/`. This document exists so the 12-file standard is complete and so nobody searches `backend/app/models/` or `backend/migrations/versions/` for a PR-058 artefact.

---

## 2. Schema changes

None.

| Check | Result (static read, 2026-10-03) |
| --- | --- |
| New model file in `backend/app/models/` | none |
| Change to `backend/app/models/__init__.py` | none attributable to PR-058 (`scripts/P058.ps1` writes no model) |
| New revision in `backend/migrations/versions/` | none attributable to PR-058. At review time the chain runs `0002` … `0051_release_acceptance`, then nine `0052_*` branch revisions merged by `0053_mockscreen_merge` (dated 2026-10-03, from the mock-screen alignment work); none of these is written by `scripts/P058.ps1` |
| New Pydantic schema in `backend/app/schemas/` | none |
| Seed or backfill script | none |

The generator still runs `python -m alembic upgrade head` in its verification block. That is a cross-batch guard (a broken chain from another batch would fail PR-058's run), not a PR-058 migration. See MIGRATION.md.

---

## 3. What the audit inspects instead

The audit's "tables" are source files. It walks `frontend/src/**/*.tsx` and `frontend/src/App.tsx` and stores what it sees in the JSON report. The equivalent of a schema is the report layout below.

### 3.1 `tsx_files` rows (one per `.tsx` file)

| Column | Type | Source expression | Meaning |
| --- | --- | --- | --- |
| `file` | string | `str(path.relative_to(ROOT))` | path from the repository root; backslashes on Windows |
| `onclick` | int | `text.count("onClick=")` | click handlers of any kind |
| `buttons` | int | `len(re.findall(r"<button\b", text))` | raw HTML buttons |
| `inputs` | int | `len(re.findall(r"<input\b", text))` | raw HTML inputs |
| `antd_inputs` | int | `len(re.findall(r"<Input(?:\.\|\s\|>)", text))` | antd `Input`, `Input.Search`, `Input.Password`, ... |
| `tables` | int | `len(re.findall(r"<Table\b", text))` | antd `Table` |
| `row_keys` | int | `text.count("rowKey=")` | `rowKey` props |
| `loading_markers` | int | `loading\|Loading\|Spin\|Skeleton` | words that suggest a loading state |
| `error_markers` | int | `error\|Error\|Alert` | words that suggest an error state |
| `empty_markers` | int | `Empty\|No data\|No records\|length === 0` | words that suggest an empty state (counted only; no rule) |

Totals in the report generated 2026-10-03T08:44:37 UTC (190 rows): `onclick` 348, `buttons` 45, `inputs` 0, `antd_inputs` 220, `tables` 168, `row_keys` 168, `loading_markers` 116, `error_markers` 280, `empty_markers` 229.

### 3.2 `findings` rows

| Column | Type | Null | Notes |
| --- | --- | --- | --- |
| `severity` | string | no | `CRITICAL`, `HIGH`, `MEDIUM`, `LOW` (emitted); `INFO` reserved |
| `category` | string | no | ten categories (SPEC.md 5.1) |
| `path` | string | no | relative path or the literal `frontend/src/App.tsx` |
| `message` | string | no | fixed text per rule |
| `evidence` | string | yes | truncated snippet or counter summary; `null` for the loading/error rules |

### 3.3 `routing`

| Column | Type | Notes |
| --- | --- | --- |
| `hash_routes` | string[] | `sorted(set(re.findall(r"#[a-z0-9][a-z0-9\-/]*", text)))` over `App.tsx` |
| `count` | int | length of the list; 104 in the latest report |

### 3.4 `summary`

| Column | Type | Notes |
| --- | --- | --- |
| `severity_counts` | object | five fixed keys |
| `blocking_findings` | int | CRITICAL + HIGH |
| `status` | string | `BLOCKED` or `PASS_WITH_REVIEW` |

---

## 4. Keys, constraints and indexes

Not applicable. There is no uniqueness guarantee on `findings` (the same file can appear under several categories, and `ACCESSIBLE_NAME`/`FORM_LABEL` can appear several times for one file), and no identifier on a finding other than its position in the list. A consumer that wants to diff two generations must key on `(category, path, evidence)`.

---

## 5. Tenant isolation

Not applicable: the report contains no tenant data, only source paths and source snippets. The audit does not inspect how pages scope queries. The frontend convention it would need to check is `frontend/src/hooks/useTenantQuery.ts`, which puts the active `tenantId` into the TanStack Query key so an organisation switch never reuses another tenant's cached rows; a rule for pages that call `useQuery` directly is `Planned` (REQ-FUX-TEN-001).

---

## 6. Status and enum values

| Field | Values |
| --- | --- |
| `summary.status` | `BLOCKED`, `PASS_WITH_REVIEW` |
| `findings[].severity` | `CRITICAL`, `HIGH`, `MEDIUM`, `LOW` (`INFO` never emitted) |
| `findings[].category` | `SEMANTICS`, `ACCESSIBLE_NAME`, `FORM_LABEL`, `TABLE`, `LOADING_STATE`, `ERROR_STATE`, `RAW_IDENTIFIER`, `RESPONSIVE`, `ROUTING`, `SOURCE_HYGIENE` |

---

## 7. History and retention

- The report files are overwritten in place on every run. There is no `_history` folder and no dated copy; the only history is Git.
- `generated_at` changes on every run even when findings do not, so a regenerated report is always a diff.
- Platform rule 6 ("never overwrite filing evidence") does not apply: an audit report is review evidence, not a statutory filing artefact. The release process should nevertheless archive the report that was signed off (the PR-060 gate aggregates the then-current files; a later regeneration changes what the gate would read).

---

## 8. Integrity gaps

1. No stable finding identifier; diffs between runs must be reconstructed from `(category, path, evidence)`.
2. `path` is platform-dependent (`frontend\src\...` on Windows), so a Linux CI report and a Windows developer report differ textually for identical findings.
3. The Markdown and JSON are produced from one in-memory object, so they agree at generation time, but nothing re-checks that the committed pair came from the same run.
4. A file that fails UTF-8 decoding is read as empty and silently yields a row of zeros, which looks like a clean file.
5. The JSON runs to several thousand lines (3,862 lines, 114 KB for the 08:44:37 UTC generation; 3,693 lines, 107 KB for the current 09:57:09 UTC generation) because `tsx_files` stores a row for every file; a consumer only needs `summary` and `findings`.

---

## 9. Data retention and immutability notes

The report should be treated as immutable once referenced in `docs/release/PRODUCTION_SIGNOFF_CHECKLIST.md`. Practically that means recording the `generated_at` and, ideally, the Git revision in the sign-off evidence (ACCEPTANCE.md section 6), because the file itself will be regenerated by the next batch run. A dated copy under a release folder is `Planned`; nothing in the tree does it.
