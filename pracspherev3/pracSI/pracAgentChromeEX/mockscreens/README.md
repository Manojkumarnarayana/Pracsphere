# Mockscreens

Static, self-contained HTML (inline CSS, no scripts, no external assets) in an Ant Design 6 look with Indian sample
data. All companies, people, DINs, CINs and SRNs are fictional; identifiers are masked the way the product masks them.
Open `index.html` in a browser. PNG renders are in `png/` (side panel at 400x800, console at 1440x900).

These are target designs for the build; nothing here is wired to the backend. The live console currently shows a
placeholder page per screen that links back to the file named here.

## Extension side panel (400 px)
| File | Screen | Requirement IDs |
|---|---|---|
| `ext-signin.html` | Not connected: connect through PracSphere sign-in (console pairing), human-step notice, sites the extension can access | EXT-02, EXT-03, EXT-04, EXT-05, SEC-01 |
| `ext-pick.html` | Signed in: run requests assigned to me, entity search, form list for the active portal (DIR-3 KYC, INC-22, SH-7, AOC-4, MGT-7, GST REG-01) with review status, source, purpose, data class | SEL-01, SEL-02, SEL-03, SEL-04, PBK-05 |
| `ext-run-checklist.html` | Run checklist "5 / 9 done": green ticks, done by hand, a failed step with Retry / Done by hand, pending human steps, Run from here, Abandon | RUN-02, RUN-03, RUN-04, RUN-05, RUN-07, RUN-10 |
| `ext-human-step.html` | Step paused at `waiting_for_human`: "Enter the captcha and click Continue", verify-failed reason, Done by hand | HUM-01, HUM-02, HUM-03, HUM-05 |
| `ext-preview.html` | Field diff before fill (DIR-3 KYC): page value vs value to fill, same / differs / missing, unticked field, PII masked until reveal | FIL-01, FIL-02, FIL-03, FIL-07, PII-01, PII-02, PII-03, PBK-05 |
| `ext-results.html` | Results captured: SRN, challan number, amount, filing date, portal status, attached PDFs, confirm and send to PracROC | RES-01, RES-02, RES-03, RES-04, RES-05 |

## Admin console (1440 px)
| File | Screen | Requirement IDs |
|---|---|---|
| `console-runs.html` | Runs list with counters, filters, progress "n / total done", status, result reference | CON-01, RUN-11, RUN-07 |
| `console-run-detail.html` | Run detail: checklist with screenshots per step (none on captcha), retry history, done by hand, results, files, webhook deliveries, PII reveals | CON-02, RUN-05, RUN-09, RES-04, PII-04 |
| `console-playbooks.html` | Playbooks library: version, review status, selector health, engines (extension / browser), portal-change warning | CON-03, PBK-05, PBK-06, PBK-08, PBK-09 |
| `console-playbook-editor.html` | Playbook editor: outline, step form, field mapping table, lint errors (unknown source path, submit click must be human) | CON-04, PBK-02, PBK-03, PBK-04, PBK-07 |
| `console-portals.html` | Portals & permissions: portal list and pacing, extension permissions from the manifest, extension sessions with revoke, source connections, incoming service keys | CON-05, EXT-02, EXT-04, SEC-04, SRC-03 |
| `console-audit.html` | Audit log: tenant rows, PII reveals with purpose, no values | CON-06, AUD-01, AUD-02, AUD-03, PII-04 |
