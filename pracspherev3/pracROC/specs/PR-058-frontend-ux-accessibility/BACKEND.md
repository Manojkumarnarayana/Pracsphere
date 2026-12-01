# PR-058-frontend-ux-accessibility — BACKEND.md

## 1. Purpose

Describe the code PR-058 adds on the Python side: the audit runner (`scripts/audit/frontend_ux_accessibility_audit.py`), function by function, the generator's verification block, and how the PR-060 gate consumes the output. PR-058 adds nothing under `backend/app/`: no model, schema, router, service, repository, dependency or worker. Read in the working tree on 2026-10-03; nothing executed.

---

## 2. Module layout

```text
scripts/
  P058.ps1                                   generator (739 lines): writes 6 files, runs 7 checks
  audit/
    frontend_ux_accessibility_audit.py       runner (369 lines, UTF-8 with BOM, stdlib only)
backend/
  tests/
    test_frontend_ux_accessibility_hardening.py   2 tests
    test_frontend_route_hygiene.py                3 tests
docs/
  audits/
    PR058-README.md                          evidence note (8 lines)
    pr058-frontend-ux-accessibility.json     generated
    pr058-frontend-ux-accessibility.md       generated
specs/
  PR-058-frontend-ux-accessibility/          this folder (README.md and SPEC.md originally generated)
```

The runner does not import anything from `backend/app` and does not use `scripts/audit/audit_rules.py` (the shared syntax-tree rules of PR-052 to PR-057 are Python-AST based and do not apply to TSX). It is text and regular expressions only.

---

## 3. Runner constants

| Name | Value | Use |
| --- | --- | --- |
| `ROOT` | `Path(__file__).resolve().parents[2]` | repository root |
| `FRONTEND` | `ROOT / "frontend"` | — |
| `SRC` | `FRONTEND / "src"` | scan root |
| `OUTPUT` | `ROOT / "docs" / "audits"` | report folder |

---

## 4. Functions

### 4.1 `add(findings, severity, category, path, message, evidence=None)`

Appends `{"severity", "category", "path": str(path), "message", "evidence"}` to the shared list. No validation of the severity string; the gate's tolerance (unknown → HIGH) is the only guard.

### 4.2 `read(path)`

`path.read_text(encoding="utf-8-sig")`; on `UnicodeDecodeError` returns `""`. A file that cannot be decoded therefore produces a `tsx_files` row of zeros and no finding. No other exception is caught (a permission error would abort the run).

### 4.3 `scan_tsx(findings) -> rows`

For each `path in sorted(SRC.rglob("*.tsx"))`:

1. Builds the counters row (`file`, `onclick`, `buttons`, `inputs`, `antd_inputs`, `tables`, `row_keys`, `loading_markers`, `error_markers`, `empty_markers`) — see DATABASE.md 3.1 for each expression.
2. Applies the nine rules in this order, each calling `add()`:

| Order | Rule | Severity / category | Match scope |
| --- | --- | --- | --- |
| 1 | `re.search(r"<(?:div|span)[^>]*onClick=", text, re.S)` | MEDIUM `SEMANTICS` | first match; evidence `[:180]` |
| 2 | `re.finditer(r"<img\b([^>]*)>", text, re.S)`, attrs without `alt=` | MEDIUM `ACCESSIBLE_NAME` | each match; evidence `[:180]` |
| 3 | `re.finditer(r"<button\b([^>]*)>(.*?)</button>", text, re.S)`, body stripped of tags is empty and attrs lack `aria-label=` and `title=` | HIGH `ACCESSIBLE_NAME` | each match; evidence `[:200]` |
| 4 | `re.finditer(r"<input\b([^>]*)>", text, re.S)`, attrs lack all of `aria-label=`, `aria-labelledby=`, `placeholder=`, `id=` | MEDIUM `FORM_LABEL` | each match; evidence `[:180]` |
| 5 | `row["tables"] > row["row_keys"]` | LOW `TABLE` | once; evidence `tables=n rowKey=m` |
| 6 | `row["loading_markers"] == 0 and "useEffect(" in text and any(m in text for m in (".then(", "await ", "list", "get"))` | LOW `LOADING_STATE` | once; no evidence |
| 7 | `row["error_markers"] == 0 and (".then(" in text or "await " in text)` | LOW `ERROR_STATE` | once; no evidence |
| 8 | `re.search(r"\{(?:row|event|service|assessment|acceptance)\.[a-zA-Z_]*id\}", text)` | LOW `RAW_IDENTIFIER` | first match; evidence is the match |
| 9 | `re.search(r"(?:width|minWidth|maxWidth)\s*:\s*(?:[5-9]\d\d|1\d{3,})", text)` and `"overflow" not in text` | LOW `RESPONSIVE` | first match; evidence is the match |

Returns the list of rows. Observations from reading the rules against the tree:

- Rule 1 uses `[^>]*` with `re.S`, so a `<div` whose attributes span lines is still matched, but only the first per file is reported.
- Rule 3 is case-sensitive: antd `<Button icon={<X />} />` (self-closing, capital B) never matches; neither does a `<button>` whose only child is `{children}`.
- Rule 4 can never fire on this codebase today (0 raw `<input>`); antd `<Input` is counted in `antd_inputs` and ignored by the rule.
- Rule 6's `"list"`/`"get"` substrings match ordinary words (`listRbacRoles`, `getState`, `budget`), so almost any file with `useEffect(` is "async".
- Rule 7 ignores `catch`, `onError`, `isError` spelled differently and `QueryState`; it is satisfied by any occurrence of `error`, including a variable name.
- Rule 8's prefix list reflects the PR-047 to PR-051 pages (`event`, `service`, `assessment`, `acceptance`); other prefixes (`item.id`, `record.id`) are not matched.
- Rule 9 is suppressed by the word `overflow` anywhere in the file, including comments; the threshold `[5-9]\d\d|1\d{3,}` is 500 px or more.

### 4.4 `scan_routing(findings) -> dict`

- If `SRC / "App.tsx"` does not exist: `add(... "CRITICAL", "ROUTING", "frontend/src/App.tsx", "App.tsx missing.")` and return `{}`.
- Otherwise, for each of three labelled patterns — `("line starting /api/", ^\s*/api/ MULTILINE)`, `("malformed URL", https?:/(?!/))`, `("hash assignment corruption", =\s*#)` — the first match adds a HIGH `SOURCE_HYGIENE` finding with the label as message.
- Returns `{"hash_routes": sorted(set(re.findall(r"#[a-z0-9][a-z0-9\-/]*", text))), "count": len(...)}`.

Note that `=\s*#` would also match a legitimate `hash = '#x'` only if the quote were missing; the current `App.tsx` writes `window.location.hash = ''` and template strings, so it is clean. The pattern is the same one the PowerShell scan in the generator applies to every `.ts`/`.tsx` file.

### 4.5 `summary(findings) -> dict`

`Counter` over severities → `severity_counts` with the five fixed keys → `blocking_findings = CRITICAL + HIGH` → `status = "BLOCKED" if blocking else "PASS_WITH_REVIEW"`.

### 4.6 `markdown(report) -> str`

Builds the Markdown described in API.md 3.3: title, `Generated:`, `Overall status:`, severity bullets, `TSX files scanned`, `Hash routes inventoried`, one `### SEVERITY - CATEGORY` block per finding (path, message, optional evidence), and the fixed seven-item "Manual Verification Still Required" list. If there are no findings it writes "No findings detected by this source-level UX/accessibility audit."

### 4.7 `main()`

```python
report = {"generated_at": now_utc_iso, "tsx_files": scan_tsx(findings), "routing": scan_routing(findings)}
report["findings"] = findings
report["summary"] = summary(findings)
OUTPUT.mkdir(parents=True, exist_ok=True)
json_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
md_path.write_text(markdown(report), encoding="utf-8")
print(...)  # four lines: JSON path, Markdown path, Status, Severity counts
```

Exit code is always 0 (no `sys.exit` on `BLOCKED`). Reports are written without a BOM.

---

## 5. Generator verification block (`scripts/P058.ps1`, lines 595 to 739)

| Step | Command (as the generator runs it) | Fails the batch when |
| --- | --- | --- |
| 1 | `Push-Location frontend; npx tsc --noEmit` | non-zero exit |
| 2 | PowerShell loop over `frontend/src` `*.ts,*.tsx`: any line matching `^\s*/api/`, `=\s*#` or `https?:/(?!/)` | any match (`throw "Corrupted frontend patterns detected."`) |
| 3 | `Push-Location backend; <python> -c "import app.main"` | non-zero exit |
| 4 | `Push-Location backend; <python> -m alembic upgrade head` | non-zero exit |
| 5 | `Push-Location backend; <python> -m pytest tests/test_frontend_ux_accessibility_hardening.py tests/test_frontend_route_hygiene.py` | non-zero exit |
| 6 | `<python> scripts/audit/frontend_ux_accessibility_audit.py` (from the repository root, no `Push-Location`) | non-zero exit (never, as written) |
| 7 | `Test-Path` on both report files | either missing |

`<python>` is `backend\.venv\Scripts\python.exe` when it exists, else `python` on `PATH`. `Run-NativeCheck` treats a non-zero `$LASTEXITCODE` as failure; `Run-PowerShellCheck` treats a thrown exception as failure. On any failure the script prints `PR-058 APPLIED WITH VERIFICATION FAILURES` and exits 1; on success it prints the Markdown report path and "Manual keyboard, screen-reader and responsive testing is still required." Step 6's result is not inspected for `BLOCKED`, so a blocked audit still ends in `COMPLETED`.

---

## 6. Gate integration (`scripts/audit/final_release_gate.py`, PR-060)

- `REQUIRED_AUDITS` contains `"pr058-frontend-ux-accessibility.json"`.
- `load_prior_reports()` adds the name to `missing` when the file does not exist (the gate status then becomes `INCOMPLETE` in `determine_status()`); otherwise it reads it with `utf-8-sig` and substitutes `invalid_report()` (one synthetic CRITICAL `REPORT_PARSE`) when the file is unparseable, not an object or lacks a `findings` list.
- `aggregate_findings()` upper-cases each severity, maps unknown strings to HIGH, counts CRITICAL/HIGH as blocking, and adds a `REPORT_SUMMARY_MISMATCH` finding when `summary.severity_counts` claims more CRITICAL/HIGH than are listed.

The practical contract for the runner is therefore: keep the file name, keep `findings` a list, keep severities canonical, keep `summary.severity_counts` consistent with the list.

---

## 7. Validation and business rules enforced

Only the thirteen rules above. There is no configuration file, no allow-list, no per-file suppression comment, no severity override. Changing a threshold means editing the runner (and, if the generator is re-run, its embedded copy).

---

## 8. Authorization, history, audit recording

Not applicable: a local script with filesystem access. It writes only under `docs/audits/`. There is no record of who ran it or on which revision beyond `generated_at`.

---

## 9. Error handling

- Decode errors: swallowed per file (section 4.2).
- Missing `App.tsx`: CRITICAL finding, run continues.
- Missing `frontend/src`: `rglob` yields nothing, `App.tsx` missing → one CRITICAL, report written with zero rows.
- Any other exception (permissions, disk full): propagates; the generator's step 6 then fails.

---

## 10. Target-state items not built (`Planned`)

| Item | Description |
| --- | --- |
| Rule configuration | `scripts/audit/frontend_ux_rules.json` (proposed) holding thresholds, prefix lists, marker sets and an allow-list of non-page files (`App.tsx`, `AuthBootstrap.tsx`, `CommandPalette.tsx`) |
| antd-aware rules | `<Button` without children and without `aria-label`/`Tooltip`; `<Input`/`<Select`/`<DatePicker` outside `Form.Item label=` and without `aria-label`; `<Modal`/`<Drawer` without `title` |
| Empty-state and keyboard rules | emit `EMPTY_STATE` when a file has `<Table` or a list render and `empty_markers == 0`; emit `KEYBOARD` for `onMouseDown` without `onKeyDown`, `tabIndex={-1}` on focusable content, `autoFocus` inside routed pages |
| Structural route inventory | parse `staticRoutes` keys and `patternRoutes` regexes; cross-check `navigation.ts`; flag direct `window.location.hash =` under `pages/` |
| Tenant-query rule | flag `useQuery(` in `pages/` that is not `useTenantQuery(` |
| Exit code | `sys.exit(1)` when `status == "BLOCKED"`; generator checks it |
| Portable paths | `path.relative_to(ROOT).as_posix()` |
| Provenance | `git rev-parse HEAD` (if available) and a SHA-256 over the sorted file list and sizes in the report |
| Rule unit tests | pytest fixtures per rule (ACCEPTANCE.md 4.2) |
| CI | a workflow step running the runner and failing on `BLOCKED`; `.github/workflows/*.yml` are manual placeholders today |
