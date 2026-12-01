# PracBrowser Specification Index

Status: **v0.1 draft** (2026-10-30) - Scope root: `pracSI/pracBrowser/`

This folder is the implementation contract for PracBrowser. The README states intent; these files define behaviour,
boundaries, APIs and acceptance criteria. PracBrowser has two parts on one backend (spec 01 section 2a): a desktop
browser (planned) and the headless job service, whose first slice was built on 2026-10-30 (statuses in
`02-FUNCTIONAL-REQUIREMENTS.md`; verified against the local synthetic mock portal only). Shared rules: repo-root `CLAUDE.md`, `PLATFORM-CONTRACTS.md`,
`pracSI/SUITE-CONTRACTS.md` and `pracSI/CLAUDE.md`. Nothing here relaxes them.

## 1. How to read
- **Normative language.** MUST / MUST NOT / SHOULD / MAY follow RFC 2119.
- **Requirement IDs.** `JOB-` jobs and intake, `RUN-` worker and runner, `STP-` job steps (checklist), `SES-` portal
  sessions, `HUM-` human-step handoff and live view, `PBK-` playbooks, `SCH-` schedules, `FIL-` downloaded files and
  evidence, `INT-` integrations, `AUD-` audit and events, `SET-` settings, `SEC-` security and privacy, `NFR-`
  non-functional, `DBK-` desktop backend, `VLT-` PracSIVault leases, `DFL-` desktop sign-in fill from PracSIVault.
- **Status labels.** **B** Built (implemented and tested), **P** Partial (implemented with a stated gap),
  **PL** Planned (not implemented).

## 2. Files
| File | Content |
|---|---|
| 01-PRODUCT-OVERVIEW | purpose, scope, out of scope (write actions), personas, boundary with pracAgentChromeEX and PracVault |
| 02-FUNCTIONAL-REQUIREMENTS | requirements per module with IDs and status |
| 03-DATA-MODEL | tables, columns, constraints, enumerations |
| 04-API-SURFACE | every route, grant level and key errors |
| 05-JOB-AND-SESSION-RULES | job types, job and session lifecycles, pacing, retries, human-step handoff, playbook format |
| 06-INTEGRATIONS | PracAuth, PracHub, pracAgentChromeEX, calling apps (webhooks), pracAI vault, PracVault |
| 07-NON-FUNCTIONAL | performance, limits, security, operability |
| 08-ACCEPTANCE-CRITERIA | testable acceptance list |
| 09-OPEN-QUESTIONS | undecided items |

## 3. Mandatory invariants
1. **Read-mostly.** v1 jobs only read, check status and download. A playbook containing a step that files, submits,
   pays, signs (DSC) or otherwise changes portal state MUST be refused by the worker. Write work belongs to
   pracAgentChromeEX with a person present.
2. **Human steps stay human.** Captcha, OTP, DSC, final submit and payment stop the job at `waiting_for_human`. There
   is no captcha solving, no captcha-solving service, no OCR of captchas and no use of `pracCaptha`.
3. **Ordinary conduct.** No stealth plugins, fingerprint spoofing, user-agent rotation or proxy rotation. One running
   job per portal session. A pause of 1-3 s (configurable, never below 1 s) between actions.
4. **No stored passwords.** A session is browser storage state captured after a person signed in interactively,
   encrypted with MultiFernet and revocable. Usernames are kept for display only; passwords and OTPs never reach the
   database, the logs or the screenshots store (the live view masks password fields).
5. **Data class on every job.** Missing `data_class` = `personal_sensitive`. Every job records `purpose` and
   `party_ids`. Evidence files inherit the job's `data_class`.
6. **Checklist, not pipeline** (root hard rule 3). Job steps are shown as a checklist "n / total done"; a failed or
   human step can be retried or marked done by hand with a note; nothing locks a step except its own evidence.
7. **Evidence per step.** Every executed step stores a screenshot and an HTML snapshot (with secrets masked) and a log
   line.
8. Every state-changing action writes a local audit row and an outbox event in the same transaction.
9. Playbooks are data fetched from pracAgentChromeEX (`GET /api/playbooks`), pinned by version on each job; Python code
   holds no portal selectors.
- `11-BROWSEROS-INSPIRATION.md` - ideas taken from BrowserOS: MCP endpoint, Live board, Replay (built 2026-11-02); open Q-30..32.
