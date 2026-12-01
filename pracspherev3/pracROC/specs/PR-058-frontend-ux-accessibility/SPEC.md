# PR-058-frontend-ux-accessibility — SPEC.md

## 1. Specification

| Field | Value |
| --- | --- |
| ID | PR-058 |
| Name | Frontend UX & Accessibility Hardening |
| Product | PracROC |
| Status | Partial — audit runner, tests and reports exist; accessibility tooling, empty-state and keyboard rules, and remediation of the Low findings (177 in the report generated 2026-10-03T09:57:09 UTC) are open |
| Priority | High (mandatory evidence in `docs/release/PRODUCTION_SIGNOFF_CHECKLIST.md`; required input of the PR-060 gate) |
| Type | Hardening / audit batch (no schema, no API, no screen) |
| Dependencies | PR-001 (frontend scaffold, hash router), PR-047 to PR-051 (pinned dashboards and routes), PR-052 (report conventions, corruption scan), PR-053 (Playwright scaffold); consumed by PR-060 |

---

## 2. Purpose

Give the release process repeatable, source-level evidence about the usability and accessibility of the PracROC frontend, so that a reviewer can see, per file, where the user interface relies on non-semantic click targets, unlabeled controls, keyless tables, missing loading or error feedback, exposed internal identifiers and fixed-width layouts, and so that the final release gate has a machine-readable report to consume. The batch deliberately stops at reporting: it names the risk and the file; the owning feature batch fixes it.

---

## 3. Objectives

1. Scan every `frontend/src/**/*.tsx` file and emit a finding per rule with severity, category, path, message and evidence.
2. Inventory the hash routes visible in `frontend/src/App.tsx` and detect three known source-corruption signatures there.
3. Derive an overall status that blocks on CRITICAL or HIGH findings and otherwise asks for review.
4. Write a JSON report the PR-060 gate can parse and a Markdown report a human can read.
5. Pin, with tests, the runner's shape, the `rowKey` discipline on the newest dashboards and the presence of their routes.
6. State explicitly which checks remain manual (keyboard, focus, screen reader, contrast, responsive, zoom, validation messaging).

---

## 4. Scope

### In

- `scripts/audit/frontend_ux_accessibility_audit.py` and its two scans.
- `backend/tests/test_frontend_ux_accessibility_hardening.py`, `backend/tests/test_frontend_route_hygiene.py`.
- `docs/audits/pr058-frontend-ux-accessibility.{json,md}`, `docs/audits/PR058-README.md`.
- `scripts/P058.ps1` verification block (tsc, corruption scan, backend import, alembic, pytest, audit, report existence).
- Target rules for an accessible frontend, recorded in section 10 and REQUIREMENTS.md as `Planned` where not built.

### Out

- Remediation of findings; runtime accessibility testing; antd internals; design tokens; backend audits; mock images.

---

## 5. Domain model and business rules

PR-058 has no persistent domain. Its "model" is the report.

### 5.1 Finding

```json
{
  "severity": "LOW",
  "category": "RESPONSIVE",
  "path": "frontend\\src\\pages\\rbac\\RbacDashboardPage.tsx",
  "message": "Large fixed width detected without obvious overflow handling.",
  "evidence": "maxWidth: 1450"
}
```

Severity values actually emitted by the runner: `CRITICAL`, `HIGH`, `MEDIUM`, `LOW`. `INFO` is counted in the summary but no rule emits it.

Category values actually emitted: `SEMANTICS`, `ACCESSIBLE_NAME`, `FORM_LABEL`, `TABLE`, `LOADING_STATE`, `ERROR_STATE`, `RAW_IDENTIFIER`, `RESPONSIVE`, `ROUTING`, `SOURCE_HYGIENE`. The original SPEC also listed `KEYBOARD` and `EMPTY_STATE`; neither has a rule in the code.

### 5.2 Rules as built (`scan_tsx`, one pass per `.tsx` file)

| # | Category | Severity | Rule (regular expression, `re.S` where noted) | Occurrences reported |
| --- | --- | --- | --- | --- |
| 1 | `SEMANTICS` | MEDIUM | `<(?:div\|span)[^>]*onClick=` (`re.S`) | first match per file |
| 2 | `ACCESSIBLE_NAME` | MEDIUM | `<img\b([^>]*)>` whose attributes lack `alt=` | every match |
| 3 | `ACCESSIBLE_NAME` | HIGH | `<button\b([^>]*)>(.*?)</button>` whose body, with tags stripped, is empty and whose attributes lack `aria-label=` and `title=` | every match |
| 4 | `FORM_LABEL` | MEDIUM | `<input\b([^>]*)>` whose attributes lack all of `aria-label=`, `aria-labelledby=`, `placeholder=`, `id=` | every match |
| 5 | `TABLE` | LOW | count of `<Table\b` greater than count of `rowKey=` | once per file |
| 6 | `LOADING_STATE` | LOW | no `loading\|Loading\|Spin\|Skeleton` in the file, and `useEffect(` present, and any of `.then(`, `await `, `list`, `get` present | once per file |
| 7 | `ERROR_STATE` | LOW | no `error\|Error\|Alert` in the file, and `.then(` or `await ` present | once per file |
| 8 | `RAW_IDENTIFIER` | LOW | `\{(?:row\|event\|service\|assessment\|acceptance)\.[a-zA-Z_]*id\}` | first match per file |
| 9 | `RESPONSIVE` | LOW | `(?:width\|minWidth\|maxWidth)\s*:\s*(?:[5-9]\d\d\|1\d{3,})` and the word `overflow` absent from the file | first match per file |

Evidence is truncated to 180 characters (200 for rule 3). Files that fail to decode as UTF-8 are read as an empty string and silently produce no findings and zero counters.

### 5.3 Rules as built (`scan_routing`, `frontend/src/App.tsx` only)

| # | Category | Severity | Rule |
| --- | --- | --- | --- |
| 10 | `ROUTING` | CRITICAL | `App.tsx` does not exist (scan returns `{}` and no route inventory) |
| 11 | `SOURCE_HYGIENE` | HIGH | a line starting with `/api/` (`^\s*/api/`, multiline) |
| 12 | `SOURCE_HYGIENE` | HIGH | a malformed URL `https?:/(?!/)` |
| 13 | `SOURCE_HYGIENE` | HIGH | a hash-assignment corruption `=\s*#` |

The route inventory is `sorted(set(re.findall(r"#[a-z0-9][a-z0-9\-/]*", text)))`. It therefore captures `#logout` from the sign-out comparison and truncates pattern routes at the first backslash (`#validation-runs` from `^#validation-runs\/`). It does not parse `staticRoutes` or `patternRoutes` structurally.

### 5.4 Status derivation (`summary`)

```text
blocking_findings = CRITICAL + HIGH
status = "BLOCKED" if blocking_findings > 0 else "PASS_WITH_REVIEW"
```

There is no `PASS`. Medium and Low findings never change the status.

### 5.5 Per-file counters (`tsx_files` rows)

`file`, `onclick` (`onClick=`), `buttons` (`<button\b`), `inputs` (`<input\b`), `antd_inputs` (`<Input(?:\.|\s|>)`), `tables` (`<Table\b`), `row_keys` (`rowKey=`), `loading_markers`, `error_markers`, `empty_markers` (`Empty|No data|No records|length === 0`). Totals in the report generated 2026-10-03T08:44:37 UTC (190 rows; marker counters are summed match counts, not file counts): 348 `onClick=`, 45 `<button`, 0 `<input`, 220 antd `<Input`, 168 `<Table`, 168 `rowKey=`, 116 loading markers, 280 error markers, 229 empty markers.

---

## 6. Architecture and flow

```text
scripts/P058.ps1  (generator; also the reference runbook)
   |-- writes  scripts/audit/frontend_ux_accessibility_audit.py
   |-- writes  backend/tests/test_frontend_ux_accessibility_hardening.py
   |-- writes  backend/tests/test_frontend_route_hygiene.py
   |-- writes  docs/audits/PR058-README.md
   `-- verification block
         1. frontend:  npx tsc --noEmit
         2. PowerShell corruption scan  frontend/src/**/*.ts,*.tsx
              ^\s*/api/     =\s*#     https?:/(?!/)
         3. backend:   python -c "import app.main"
         4. backend:   python -m alembic upgrade head
         5. backend:   python -m pytest tests/test_frontend_ux_accessibility_hardening.py
                                        tests/test_frontend_route_hygiene.py
         6. python scripts/audit/frontend_ux_accessibility_audit.py
              main()
                |-- scan_tsx(findings)     -> tsx_files rows + findings (rules 1-9)
                |-- scan_routing(findings) -> {hash_routes, count} + findings (rules 10-13)
                |-- summary(findings)      -> severity_counts, blocking_findings, status
                |-- json.dumps(report)     -> docs/audits/pr058-frontend-ux-accessibility.json
                `-- markdown(report)       -> docs/audits/pr058-frontend-ux-accessibility.md
         7. report-existence check (both files must exist)

scripts/audit/final_release_gate.py (PR-060)
   `-- REQUIRED_AUDITS includes pr058-frontend-ux-accessibility.json
         missing                -> listed in missing_reports; gate status INCOMPLETE
         unparseable / no list  -> invalid_report(): synthetic CRITICAL REPORT_PARSE
         unknown severity string -> counted as HIGH
```

The runner has no dependency on the backend package, the database or Node; it needs only Python 3 and the repository checkout. The generator nevertheless runs `alembic upgrade head` and `import app.main` as a cross-batch guard.

---

## 7. Data model summary

No tables, no migration. The only persisted artefact is the JSON report:

```text
report
  generated_at   ISO-8601 UTC string
  tsx_files[]    one row per .tsx file (section 5.5)
  routing        { hash_routes: string[], count: int }   (or {} when App.tsx is missing)
  findings[]     Finding (section 5.1)
  summary        { severity_counts{CRITICAL,HIGH,MEDIUM,LOW,INFO}, blocking_findings, status }
```

See DATABASE.md for what the audit inspects in place of a schema.

---

## 8. API summary

PR-058 declares no FastAPI route. It changes no router, schema or dependency. See API.md for the report contract that stands in for an API, and for the planned (not built) read-only evidence endpoint.

---

## 9. Frontend summary

PR-058 adds no screen and changes no page. It audits the whole tree and, through its tests, pins five existing dashboards and five hash routes. As built at review time:

- 191 `.tsx` files; 162 pages; 24 pages render `PendingScreen`; 54 pages use `QueryState`; 99 pages import from `components/ui`; 51 pages still use the legacy `<main style={{ padding: 24, maxWidth: N, margin: '0 auto' }}>` frame.
- Shell accessibility present in code: `:focus-visible` outline (`global.css` line 69), `<nav aria-label="Main">` with `aria-current="page"` and `aria-expanded` in `Sidebar.tsx`, `aria-label` on icon buttons in `Topbar.tsx`, `role="listbox"`/`role="option"`/`aria-selected` plus arrow-key handling in `CommandPalette.tsx`, `<main>` + `<h1>` + breadcrumb `<nav aria-label="Breadcrumb">` in `Page.tsx`, `role="search"` in `FilterBar.tsx`.
- No lint rules, no axe, no Playwright configuration; five vitest files exist (`App.test.tsx`, `app/navigation.test.ts`, `app/routes.test.tsx`, `utils/compliance.test.ts`, `utils/format.test.ts`), none with an accessibility assertion.

FRONTEND.md has the route table, the per-category finding distribution and the page-by-page wiring status for the pinned pages.

---

## 10. Platform-rule compliance

| Platform rule | How PR-058 relates | Status |
| --- | --- | --- |
| 1. No MCA form logic in UI components | Not touched; the audit does not look for it. A `FORM_LOGIC` rule (statutory constants in `.tsx`) would be a natural extension | Planned |
| 2. Configurable compliance rules | Not applicable to this batch | — |
| 3. Tenant isolation | Not audited by PR-058 (PR-052/PR-056). The frontend's `useTenantQuery` puts `tenantId` in the cache key; the audit does not check that pages use it | Partial (frontend side unaudited) |
| 4. Audit sensitive mutations | The audit itself is read-only on source; it writes only `docs/audits/` | Built |
| 5. Human review of AI-derived data | Not applicable | — |
| 6. Never overwrite filing evidence | The audit report is regenerated in place on every run; it is review evidence, not filing evidence. Prior generations are not kept | Partial (no history of reports) |
| 7. Schema change via migrations | No schema change; generator still runs `alembic upgrade head` | Built |
| 8. Integration adapters | Not applicable | — |
| 9. Provenance | `generated_at` is stored; the Git revision and the scanned tree's hash are not | Partial |
| 10. Maker-checker | Sign-off is the human step in `docs/release/PRODUCTION_SIGNOFF_CHECKLIST.md`; the report itself has no reviewer field | Partial |
| 11. Acceptance checklist | ACCEPTANCE.md here; `⬜ NOT ACCEPTED` | Planned |

Accessibility requirements that the platform should meet and that this audit only approximates (`DESIGN.md` section 10): visible focus, no colour-only status, tag contrast, `aria-label` + tooltip on icon-only buttons, wrapping stat grids, right rail under the main column below 1280 px, icon sidebar below 900 px, horizontal scrolling for wide tables.

---

## 11. Non-functional requirements

| Requirement | As built |
| --- | --- |
| Runs offline with Python 3 only | Yes; imports `json`, `re`, `collections`, `datetime`, `pathlib` |
| Deterministic for the same tree | Findings yes (sorted file walk); `generated_at` differs on every run |
| Portable report paths | No; `str(path.relative_to(ROOT))` yields backslashes on Windows |
| Robust to encoding | `read()` returns `""` on `UnicodeDecodeError`, hiding the file rather than failing |
| Bounded output | Evidence truncated to 180/200 characters; Markdown grows linearly with findings (1,300 lines at 177 findings in the report generated 2026-10-03T09:57:09 UTC) |
| Fails closed in the gate | Yes: PR-060 returns `INCOMPLETE` when the JSON is missing and substitutes `invalid_report()` (CRITICAL) when it is malformed |

---

## 12. Risks and open questions

1. A green `PASS_WITH_REVIEW` with hundreds of Low findings can be read as a pass. Should Low findings above a threshold, or any `RESPONSIVE` finding on a page that also fails the frame check, escalate to MEDIUM?
2. The Medium/High rules target raw HTML that the codebase barely uses (0 `<input>`, 3 decorative `<img>`, 44 `<button>`), so the headline "0 Medium / 0 High" says little about antd-based screens. Should antd `Button` without children and without `aria-label`, and `Input` outside a labelled `Form.Item`, be added?
3. `LOADING_STATE` fires on the word `list` or `get` anywhere in a file that also has `useEffect(`; `ERROR_STATE` ignores `catch` and is satisfied by an identifier such as `listObservabilityAlerts`; `RAW_IDENTIFIER` matches `${row.id}` inside template literals (55 of 65 matches in the latest report). False positives on `App.tsx`, `AuthBootstrap.tsx` and `CommandPalette.tsx` show the heuristics are too coarse for non-page files.
4. Should the route inventory be structural (parse `staticRoutes` keys and `patternRoutes` regexes) and cross-check `navigation.ts`, so that a sidebar link to an unrouted hash becomes a finding?
5. Who owns remediation: the batch that owns the page, or a dedicated frontend-migration batch that moves the remaining legacy-frame pages (51 in the tree at review time) onto `Page` + `QueryState`?
6. Should the report carry the Git revision and a stable hash of the scanned file list, so the gate can tell that it reflects the tree being released?

---

## 13. Definition of done

- [x] Runner exists with `scan_tsx`, `scan_routing`, `summary`, `markdown`, `main` and writes JSON + Markdown (static read).
- [x] Two test files exist and reference the runner, the five dashboards and the five routes (static read).
- [x] Reports exist under `docs/audits/` and the PR-060 gate lists the JSON (static read).
- [ ] `KEYBOARD` and `EMPTY_STATE` rules implemented or formally dropped from the SPEC.
- [ ] antd-aware accessible-name and label rules implemented.
- [ ] Route inventory cross-checked against `navigation.ts`.
- [ ] `eslint-plugin-jsx-a11y` enabled in `frontend/eslint.config.js`; axe run in Playwright on the shell and one list page.
- [ ] Remediation backlog (README Known Gaps 1) reduced to zero `RAW_IDENTIFIER` and zero `RESPONSIVE` findings on wired pages.
- [ ] Manual keyboard / screen-reader / contrast / zoom / responsive pass recorded as evidence.
- [ ] ACCEPTANCE.md signed off.

Items ticked above were verified by reading files in the working tree on 2026-10-03; nothing was executed.
