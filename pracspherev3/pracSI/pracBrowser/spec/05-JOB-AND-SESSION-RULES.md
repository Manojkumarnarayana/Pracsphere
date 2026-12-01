# 05 - Job and Session Rules

The rulebook for what the worker runs, how it paces itself, when it stops for a person, and the playbook format it
consumes. Suite rules (`SUITE-CONTRACTS.md` section 5) apply in full; nothing here relaxes them.

## 1. Job types (v1)

All v1 job types are read-only. `portal` hosts are the allowed list (SEC-01); bank portals are added per tenant only
after someone has checked that the bank's terms allow automated statement download (Q-07).

| job_type | Portal | Params (validated) | Result | Files | Typical caller | Usual human steps |
|---|---|---|---|---|---|---|
| `mca.company_master` | mca | `cin` or `llpin` | name, status, ROC, incorporation date, capital, last AGM/BS dates, address, email | master data PDF/HTML | PracROC | captcha on the search page |
| `mca.director_details` | mca | `din` | name, DIN status, companies/LLPs with appointment dates | - | PracROC | captcha |
| `mca.srn_status` | mca | `srn` | form, status (`pending_approval`, `approved`, `rejected`, `resubmission`), status date, remarks | challan / ack if offered | PracROC | captcha |
| `gst.return_status` | gst | `gstin`, `fy`, `period?`, `return_type?` | per return: ARN, filed date, status | - | PracGST | captcha (public search) or session |
| `gst.gstr2b_download` | gst | `gstin`, `period` (`MM-YYYY`) | file ids, row counts | GSTR-2B JSON/Excel | PracGST, PracFinance | OTP on session sign-in |
| `it.26as_download` | income_tax | `pan` (pii token), `ay` | file id | 26AS / AIS PDF or text | PracTax | OTP on sign-in; TRACES redirect |
| `it.intimation_download` | income_tax | `pan`, `ay` | intimation date, demand/refund amount | 143(1) intimation PDF | PracTax | password-protected PDF note (not opened) |
| `traces.request_status` | traces | `tan`, `request_no?` | request list with status | downloaded Form 16A / justification zip if available | PracTax | captcha on sign-in |
| `bank.statement_download` | `bank:<code>` | `account_ref` (pii token), `from`, `to` | file id | statement PDF/CSV | PracFinance | OTP almost always |
| `session.sign_in` | any | `portal` | session activated | - | PracBrowser itself | the whole sign-in (live view) |

New job types are added by a decision log entry, a param/result schema in `app/jobtypes/` and a playbook in
pracAgentChromeEX. A job type is either read-only or not allowed here.

## 2. Job lifecycle

```
queued ──claim──► running ──► done
   ▲                 │  │
   │   retry/backoff │  └──► waiting_for_human ──continue──► running
   └─────────────────┘            │
                     failed ◄─────┴── (timeout keeps it waiting; cancel ──► cancelled)
```

- `queued`: due when `now >= not_before` and `now >= next_attempt_at`.
- `running`: claimed by one worker (`worker_id`, `heartbeat_at`).
- `waiting_for_human`: paused with `wait_reason` + `wait_prompt` (for example "MCA asks for the captcha on the
  search page. Open the live view and type it, then press Continue.").
- `done` / `failed` / `cancelled`: closed; webhook sent (INT-01).
- Status is a fact about the job, not a gate on the user: steps are a checklist (section 4).

### Claim query (RUN-01)
```sql
SELECT j.id FROM jobs j
WHERE j.status = 'queued' AND j.not_before <= now() AND j.next_attempt_at <= now()
  AND NOT EXISTS (SELECT 1 FROM jobs r WHERE r.session_id = j.session_id
                  AND r.status IN ('running', 'waiting_for_human') AND r.id <> j.id)
ORDER BY j.priority DESC, j.created_at
FOR UPDATE SKIP LOCKED
LIMIT 1;
```
A waiting job counts as using its session, so a second job never opens the same login while a person is completing a
captcha. On SQLite (tests) the claim uses a single-writer transaction instead.

## 3. Session lifecycle

```
needs_login ──(person signs in through live view; logged_in_check passes)──► active
active ──(logged_in_check fails during a job)──► expired ──(Re-sign in, or sign in inside the waiting job)──► active
any ──(revoke by owner or admin)──► revoked   (state deleted; final)
```

- One session = one portal login. Two jobs never run on one session at once (claim query).
- What is stored: Playwright `storage_state` (cookies + local storage) as JSON, encrypted with MultiFernet
  (`SESSION_KEYS`, newest key first), plus `login_hint` (username masked, for example `ABCPx****F`). Nothing else.
- What is never stored: the password, OTPs, captcha text. The live view sends typed text to the page; it is not
  written to the log, the job row or the HTML snapshot (password and OTP inputs are blanked before the snapshot).
- Expiry: portals end sessions after inactivity (minutes to hours). PracBrowser does not keep sessions alive with
  background requests. An expired session simply sends the next job to `waiting_for_human` (`session_expired`).
- Revocation deletes `state_ciphertext` immediately and audits `session.revoke`; the owner can also log out on the
  portal side, which PracBrowser cannot see.

## 4. Steps as a checklist (root hard rule 3)
- A job's steps are the pinned playbook's steps. The UI shows "n / total done" with green ticks.
- The runner executes steps in playbook order because a browser needs it, but the record does not impose order: a
  person may mark any step done by hand (with a note, `manager`), retry any failed step, or upload the file a download
  step should have produced. A step is locked only by its own evidence (a download step needs a file to be done).
- `human` steps and trigger-detected captchas/OTPs are shown as amber "waiting for you" items in the same checklist.

## 5. Pacing and portal conduct
| Rule | Value |
|---|---|
| Delay between actions | random in [`action_delay_min_s`, `action_delay_max_s`], default 1-3 s, min never below 1 s |
| Concurrency per session | 1 (fixed) |
| Worker slots | default 2 across different sessions; max 4 |
| Jobs per session per hour | soft cap 30 (setting); excess stays queued |
| Retries | transient errors only; 3 attempts, backoff 60 s x 2^n, jitter 0-30 s |
| Navigation | only playbook hosts; no crawling, no parallel tabs |
| Browser | Playwright default Chromium, honest stable user agent, no stealth plugins, no fingerprint spoofing, no proxies |
| Captcha | never solved, never sent to a service, never OCR'd; always a human step |

## 6. Human-step handoff
1. The runner reaches a `human` step, or a `human_triggers` selector (captcha image, OTP input) appears, or the
   `logged_in_check` fails.
2. The job moves to `waiting_for_human`, the browser context stays open (up to `human_wait_minutes`, default 10), and
   the requester is notified (in-app, PracHub activity event).
3. The person opens **Human step**: the page is shown as PNG frames about once a second; clicks and typed text are
   forwarded to the page. The prompt says exactly what the portal is asking for.
4. The person types the captcha/OTP into the page and presses **I've entered the captcha/OTP, continue**. The runner
   re-checks the step's `success_check` and continues; if it fails the job stays waiting with "the portal did not
   accept it, try again".
5. If the context timed out, Continue restarts the job from the last completed step on a fresh context (sign-in steps
   again if needed).

## 7. Playbook format (shared with pracAgentChromeEX)

**As built (decision D-13):** PracBrowser accepts the shared `pracagent.playbook/1` document of pracAgentChromeEX
spec 05 for `engines: ["browser"]`, with these browser additions: `mode: "read"`, `params_schema`, `login`
(`url`, `logged_in_check`, `login_page`), `human_triggers`, step types `open` (`url` = a path on `origin`, `{{params.x}}`
templates only) and `download` (click a target that yields a file), `read.fields` (name -> selector), and `fill` fields
taking `param` (or `const`). Validator: `backend/app/services/playbook_rules.py` (refusal rules in its docstring). The
keyword list `services/sensitive-words.json` is a copy of pracAgentChromeEX `extension/src/lib/sensitive-words.json`; a
test keeps them equal. `human` kinds accepted: `captcha`, `otp`, `sign_in`, `other`; `submit`, `payment` and `dsc` are
refused (filing work). Seeds: `backend/app/seed/playbooks/*.json` (mock portal only, `verified_against: mock`).
The earlier sketch below is kept for history.

Fetched from pracAgentChromeEX `GET /api/playbooks?consumer=pracbrowser` (service key, scope `playbooks:read`). The
authoritative schema lives in pracAgentChromeEX `spec/05`; PracBrowser accepts this subset and refuses anything else.

```json
{
  "key": "mca.srn_status",
  "version": 3,
  "portal": "mca",
  "hosts": ["www.mca.gov.in"],
  "mode": "read",
  "consumers": ["pracbrowser", "pracagent"],
  "params_schema": {"srn": {"type": "string", "pattern": "^[A-Z][0-9]{8}$"}},
  "logged_in_check": null,
  "human_triggers": [{"selector": "img#captchaImage", "reason": "captcha", "prompt": "Type the captcha shown on the page."}],
  "steps": [
    {"key": "open", "title": "Open Track SRN page", "kind": "navigate", "url": "https://www.mca.gov.in/..."},
    {"key": "srn", "title": "Enter SRN", "kind": "fill", "selector": "#srn", "value": "{{params.srn}}"},
    {"key": "captcha", "title": "Captcha", "kind": "human", "reason": "captcha", "prompt": "Type the captcha, then Continue."},
    {"key": "search", "title": "Search", "kind": "click", "selector": "button#submitBtn", "success_check": {"selector": "table.srn-status"}},
    {"key": "read", "title": "Read status", "kind": "extract", "fields": {"status": "td.status", "status_date": "td.date"}}
  ]
}
```

Validation (PBK-02): `mode` must be `read`; step kinds limited to section 3 of spec 03 minus `write`; every
captcha/OTP/DSC/submit/payment step is `human`; `hosts` non-empty; templates reference only `params.*`; a `fill` of a
PII param resolves a `pii:` token through the pracAI vault at that step only. The "Search" click above is a search
button on a public lookup page, not a filing submit; playbook authors mark any button that files, submits or pays as
`kind: write` (refused here) or `kind: human`.
