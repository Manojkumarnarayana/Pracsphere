# 05 - Playbook Rules

A playbook tells an executor (the PracAgent content script, or pracBrowser's Playwright runner) how to work one
portal form: where each field is, which source value goes into it, what to check afterwards, where the human takes
over and what to read back. Playbooks are data. No playbook contains code, and no executor evaluates expressions
from a playbook beyond the operators listed here.

## 1. Document shape
```json
{
  "format": "pracagent.playbook/1",
  "key": "mca.inc22",
  "portal": "mca",
  "origin": "https://www.mca.gov.in",
  "form_code": "INC-22",
  "title": "INC-22: notice of situation or change of registered office",
  "applies_to": {"entity_kinds": ["company"], "entity_types": ["COMPANY", "SECTION_8"]},
  "engines": ["extension"],
  "purpose": "roc_filing",
  "data_class": "client_confidential",
  "pacing": {"min_ms": 1200, "max_ms": 3000},
  "source": {"app": "pracroc", "record": "filing", "required_ref": ["filing_id"]},
  "pages": [{"id": "form", "url_pattern": "/content/mca/global/en/mca/e-filing/*", "signature": ["#cin", "label:Purpose of the form"]}],
  "login": {"url": "/login", "logged_in_check": {"visible": {"css": "#logout"}},
            "fields": {"username": {"css": "#userName"}, "password": {"css": "#password"}}},
  "steps": [ ... ],
  "results": [ ... ],
  "review": {"status": "pending_professional_review", "notes": "Selectors from a saved V3 page on 2026-10-30"}
}
```
Rules:
- `format` is fixed; the linter refuses unknown formats.
- `origin` MUST be one of the portal origins in `backend/app/portals.py`. Steps run only when the active tab's
  origin equals it (SEC-05).
- `pacing` MAY tighten the range but never below 1000 ms; the tenant/user setting is clamped to the same floor.
- `data_class` is the highest class of any value the playbook fills; `personal_sensitive` if any mapping is PII.
- `login` (optional; same shape as pracBrowser's `login`, D-22): `url` a path on `origin`, `logged_in_check` a
  condition, `fields` exactly `{username, password}` selectors. `login.fields.password` is the only place a playbook
  may name a password box, and only a PracSIVault lease fills it (spec 06 s6a). Without `login.fields` a run takes
  no lease and the person signs in. Captcha/OTP on the login page stay `human` steps; nobody but the person presses
  sign-in when the portal needs a captcha first.
- Version numbers are not in the body; the backend assigns them (`playbook_versions.version`) and computes
  `body_sha256`.

## 2. Steps
Common fields on every step:
| Field | Required | Meaning |
|---|---|---|
| `id` | yes | unique within the playbook, `[a-z0-9_]+` |
| `type` | yes | `fill`, `click`, `select`, `upload`, `wait`, `read`, `human` |
| `title` | yes | checklist text shown to the user |
| `page` | no | page id from `pages`; the step's own evidence: the executor checks the page signature first |
| `guidance` | no | ordering hint text, for example "usually done after Company details" (never enforced) |
| `timeout_ms` | no | default 15000, max 120000 |
| `no_screenshot` | no | skip the after-step screenshot (pages showing full identifiers) |
| `mask_selectors` | no | elements blurred before the screenshot |
| `verify` | see below | checks after the action |
| `optional` | no | the step may be skipped without counting as failed |

There is no `depends_on`, `next` or `unlock` field. Steps are shown in array order; the order is guidance only
(repo hard rule 3).

### 2.1 `fill`
```json
{"id": "office_address", "type": "fill", "title": "Fill the registered office address", "page": "form",
 "fields": [
   {"name": "address_line1", "label": "Address line I", "selector": {"css": "#addressLine1"},
    "source": "roc.office.address_line1", "max_length": 150},
   {"name": "pin", "label": "Pin code", "selector": {"css": "#pinCode"}, "source": "roc.office.pin_code",
    "input": "type_keys", "transform": ["digits_only"]},
   {"name": "effective_date", "label": "Date of change", "selector": {"label": "Date from which the change is effective"},
    "source": "roc.filing.event_date", "format": "DD/MM/YYYY"}
 ],
 "verify": {"read_back": true}}
```
- `selector` forms (first match wins, tried in order when several are given as a list): `css`, `xpath` (absolute or
  relative to a `within` container), `label` (visible label text, exact after whitespace normalisation), `name`
  (form control name), `aria` (accessible name). Text matching is case-insensitive and trims spaces.
- `input`: `set_value` (default: set value, dispatch `input` then `change` then `blur`) or `type_keys` (per-key
  events, for fields with key listeners). Paced: the pacing delay applies between fields as well as between steps.
- `transform` (fixed list): `upper`, `lower`, `trim`, `digits_only`, `strip_spaces`, `inr_plain` (1234567.50 ->
  `1234567.50`), `inr_grouped` (-> `12,34,567.50`).
- `format` for dates: `DD/MM/YYYY`, `DD-MM-YYYY`, `YYYY-MM-DD`.
- The executor MUST refuse a selector that resolves to `input[type=password]` or to an element marked by the
  playbook or by the linter heuristics as captcha/OTP (`fill_forbidden_target`).

### 2.2 `select`
Like `fill` but for `<select>`, radio groups and portal dropdown widgets. Each field adds `match`: `value`
(option value), `text` (visible text) or `map` (a fixed table from source codes to option text, for example
`{"COMPANY": "Company limited by shares"}`).

### 2.3 `click`
```json
{"id": "open_section_b", "type": "click", "title": "Open section B", "target": {"text": "Section B", "role": "tab"},
 "verify": {"visible": {"css": "#sectionB"}}}
```
`target` uses the selector forms. The linter refuses a `click` whose target text or attributes match the submit/pay
list (section 6); such controls are only ever named in a `human` step.

### 2.4 `upload`
```json
{"id": "attach_proof", "type": "upload", "title": "Attach proof of registered office",
 "target": {"css": "input[type=file]#attachment1"}, "file": {"source": "roc.filing.attachments.office_proof",
 "accept": ["application/pdf"], "max_mb": 6}, "fallback": "human"}
```
The file comes from the source app through the backend. If the portal ignores a programmatic file set, the step
falls back to a `human` step "Attach <file name>" and the side panel offers the file to save (FIL-06).

### 2.5 `wait`
```json
{"id": "wait_form", "type": "wait", "title": "Wait for the form to load", "until": {"visible": {"css": "#cin"}},
 "timeout_ms": 30000}
```
`until` takes one condition from section 5. A `wait` that times out fails the step with `timeout`; a page whose
signature does not match fails with `portal_changed` (section 7).

### 2.6 `read`
```json
{"id": "read_srn", "type": "read", "title": "Read the SRN", "target": {"label": "SRN"},
 "pattern": "^[A-Z]{1,2}[0-9]{7,8}$", "into": "srn"}
```
`into` is one of the result keys (section 8). `pattern` is a regular expression with no look-behind, max 200
characters. Read values are shown for confirmation (RES-02).

### 2.7 `human`
```json
{"id": "captcha", "type": "human", "kind": "captcha", "title": "Captcha",
 "prompt": "Enter the captcha and click Continue", "target": {"css": "#captchaInput"},
 "verify": {"absent": {"css": ".captcha-error"}}}
```
- `kind`: `captcha`, `otp`, `dsc`, `submit`, `payment`, `other`.
- `prompt` is shown in the side panel; the executor may scroll the `target` into view and outline it, and nothing
  else. It MUST NOT focus, type, read, screenshot or click the target.
- The run stays `waiting_for_human` until the user clicks Continue and the `verify` passes (HUM-03).
- pracBrowser MUST stop a job at any `human` step (it does not do human work for anyone).

## 3. Values and sources
Value expressions are one of:
- `"source": "<path>"`: a source path (section 4).
- `"const": "..."`: a literal (for example a fixed option text).
- `"ask": {"label": "...", "type": "text|date|number"}`: the user enters the value in the preview; recorded as
  `entered_by_user`, never saved back to the source.

Missing values show as "missing" in the preview (FIL-07). There are no expressions, conditions over values or
string concatenation beyond `join` on a field: `"join": [{"source": "roc.office.address_line1"}, ", ",
{"source": "roc.office.city"}]`.

### Conditional steps
A step MAY carry `when` with a single equality on a source path:
`"when": {"source": "roc.filing.change_type", "equals": "WITHIN_LOCAL_LIMITS"}`. A step whose condition is false is
shown as `skipped` (green) with the reason.

## 4. Source paths
Namespaced dotted paths, resolved by the backend source connectors (spec 06). PII paths are flagged `pii: true` in
the connector catalogue and always travel as vault tokens until reveal.

| Namespace | Examples | Source |
|---|---|---|
| `roc.entity.*` | `cin`, `legal_name`, `entity_type`, `roc_office`, `email` | PracROC company master (`/api/v1/entities/{id}`) |
| `roc.office.*` | `address_line1`, `address_line2`, `city`, `district`, `state`, `pin_code`, `effective_from` | PracROC office history |
| `roc.director.*` | `din`, `name`, `father_name`, `dob` (pii), `pan` (pii), `aadhaar_masked` (pii), `mobile` (pii), `email` (pii), `nationality`, `address.*` | PracROC directors/KMP |
| `roc.capital.*` | `authorised`, `issued`, `subscribed`, `paid_up`, `classes[]` | PracROC share capital (SH-7) |
| `roc.filing.*` | `form_code`, `event_date`, `resolution_date`, `srn_previous`, `attachments.*` | PracROC filing / event-filing work order |
| `roc.fin.*` | `fy`, `balance_sheet.*`, `pnl.*` (AOC-4), `annual_return.*` (MGT-7) | PracROC financial statements / annual filing, PracFinance figures |
| `gst.application.*` | `legal_name`, `trade_name`, `pan` (pii), `constitution`, `state`, `principal_place.*`, `promoters[]` | PracGST registration application |
| `firm.*` | `name`, `membership_no` | PracHub tenant profile |

Repeating data (`promoters[]`, `classes[]`) is filled with a `repeat` block on a step: `"repeat": {"source":
"gst.application.promoters", "max": 10, "add_button": {"text": "Add New"}}` with field sources relative to the item
(`@.name`). Clicking "Add New" is allowed (it is not a submit control).

## 5. Verification
`verify` holds one or more of:
- `read_back: true`: each filled field is read back and compared after the same transform/format (default for `fill`
  and `select`, and required by the linter unless the field sets `verify: false` with a `reason`).
- `visible` / `absent` / `enabled` / `text_contains` / `url_matches`: a condition on a selector or the URL path.
- `all` / `any`: lists of the above (one level of nesting).

A failed verification fails the step with `verify_mismatch` (fields) or `verify_failed` (conditions), showing
expected and found values (masked for PII).

## 6. Human-step and safety lint
The linter refuses to publish (`playbook_invalid`) when:
1. a `fill`, `select` or `click` targets an element whose selector, label, name, id or text matches the captcha list
   (`captcha`, `security code`, `enter the characters`, `verification code`), the OTP list (`otp`, `one time
   password`, `mobile otp`, `email otp`), the DSC list (`dsc`, `sign`, `emsigner`, `attach dsc`, `digital
   signature`) or the submit/pay list (`submit`, `file form`, `upload form` when it uploads the whole e-form, `pay`,
   `make payment`, `proceed to pay`, `pay now`, `generate challan` followed by a payment gateway). Matching is on
   whole words of button/link text and attributes; a false positive is resolved by making the step `human`, never
   by an override flag;
2. a step of type `human` has no `prompt` or no `kind`;
3. a `fill` targets `input[type=password]`, or any field name/id contains `password` or `pwd` (declaring
   `login.fields` does not change this); `login.fields` lacks either key, has another key, or its username selector
   matches the captcha/OTP/DSC/submit/password lists or its password selector the captcha/OTP/DSC/submit lists
   (`invalid_login`, `sensitive_step_not_human`);
4. the playbook has a source path the connector catalogue does not know, or a PII path without the playbook's
   `data_class` being `personal_sensitive`;
5. `pacing.min_ms` < 1000, or `timeout_ms` > 120000;
6. a `read` pattern exceeds 200 characters or uses look-behind;
7. `origin` is not a listed portal origin.
A test runs the linter over every seeded playbook and asserts that each one has at least one `human` step of kind
`submit` (or `payment` where the portal takes fees) and that no non-human step targets a protected control.

## 7. Page signatures and portal change
Each `pages[]` entry lists `signature` selectors that must all be present. A step with a `page` checks the
signature before acting; if it fails, the step fails with `portal_changed`, the playbook version gets a health
mark, and the console shows it on the Playbooks list (PBK-09). Executors MUST NOT guess alternative selectors.

## 8. Results
```json
"results": [
  {"key": "srn", "label": "SRN", "required": true, "pattern": "^[A-Z]{1,2}[0-9]{7,8}$"},
  {"key": "challan_no", "label": "Challan number"},
  {"key": "amount_paid", "label": "Amount paid (INR)", "type": "money"},
  {"key": "ack_no", "label": "Acknowledgement number"}
]
```
Result keys: `srn`, `challan_no`, `amount_paid`, `arn`, `ack_no`, `status_text`, `trn` (GST temporary reference
number). Result values are filled by `read` steps or entered by the user, and confirmed before the webhook (RES-02).

## 9. Versioning
- `draft` versions are editable by admins; `published` is immutable; `retired` stays readable for old runs.
- A run records `playbook_version_id`; the extension checks `body_sha256` before running a step.
- Changing selectors after a portal update is a new version, with the diff shown in the editor.
- Seed playbooks live in `backend/app/seed/playbooks/<portal>/<key>.json` and are flagged
  `pending_professional_review` until a professional marks them reviewed.

## 10. First playbooks (planned seed)
| Key | Portal | Form | Human steps (minimum) |
|---|---|---|---|
| `mca.dir3kyc.web` | mca | DIR-3 KYC (web) | OTP (mobile), OTP (email), submit |
| `mca.dir3kyc.eform` | mca | DIR-3 KYC e-form | OTP (mobile, email), DSC, submit, payment where late fee applies |
| `mca.inc22` | mca | INC-22 | DSC, submit, payment |
| `mca.sh7` | mca | SH-7 | DSC, submit, payment |
| `mca.aoc4` | mca | AOC-4 | DSC, submit, payment |
| `mca.mgt7` | mca | MGT-7 | DSC, submit, payment |
| `gst.reg01` | gst | GST REG-01 (Part A and Part B) | captcha, OTP (mobile and email), DSC/EVC, submit |

MCA V3 web forms open after the user signs in to MCA with their own credentials; the user signs in by hand, and the
playbook starts from the form page. Selectors are written against saved page snapshots and verified on a live
session by a person before review (Q-02).
