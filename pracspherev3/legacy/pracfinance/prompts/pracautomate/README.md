# PracAutoMate prompt set

`prompts/pracautomatic.md` is the original master prompt. It stays the **product vision**.
These files split it into 13 sequential, self-contained parts. Each part assumes a fresh session
and rebuilds its context from `00-CONTEXT.md`, the decisions file, the APP-18 spec and the tracker.

| Part | File | PAM batches | Depends on | Stop for review? |
|---|---|---|---|---|
| 01 | 01-discovery-and-decisions.md | PAM-000 (no code) | none | **Yes**: approve the decisions |
| 02 | 02-specs-and-tracker.md | PAM-000 (spec + tracker) | 01 | **Yes**: approve APP-18 |
| 03 | 03-foundation.md | 001–005 | 02 | |
| 04 | 04-documents.md | 006, 007, 011 | 03 | |
| 05 | 05-extraction.md | 008–010 | 04 | Needs an AI/OCR key decision |
| 06 | 06-accounting-automation.md | 012–017 | 05 | Recommended (posting correctness) |
| 07 | 07-tally.md | 018–022 | 06 | Live Tally: localhost:9000, company `Test` |
| 08 | 08-bank-automation.md | 023–025 | 06 | |
| 09 | 09-gst-intelligence.md | 026–028 | 06 | |
| 10 | 10-automation-and-approvals.md | 029–032 | 06, 08, 09 (07 optional) | |
| 11 | 11-mate-assistant.md | 033–034 | 10 | |
| 12 | 12-reports-settings-audit.md | 035–037 | 10 (11) | |
| 13 | 13-hardening-and-release.md | 038–040 | all | |

**Testing:** every batch ships unit (UT), technical (TT) and functional (FT) test scripts. The
standard is in `00-CONTEXT.md`, and each part lists its minimum cases with IDs. Live Tally tests
(`tally_live`, opt-in with `PAM_TALLY_LIVE=1`) write only to company `Test` and only objects
prefixed `PAMTEST-<runid>-`, which they clean up afterwards.

**Run strictly in order.** Parts 07, 08 and 09 are logically independent, but they all add
numbered migrations and edit the same router and app shell, so running them in parallel collides.

## Running as a workflow
The saved workflow `.claude/workflows/pracautomate.js` runs the parts in order, one agent per part,
with an independent verification agent after each and one repair attempt if a part is not clean. It runs unattended and stops only if a part is still failing after repair.

- Start (full unattended run, Parts 01-13): `Workflow({name: "pracautomate"})`
- Pause for review after Parts 01 and 02: `args: {stopAtCheckpoints: true}`, then resume with `{from: "02"}`
- A range: `args: {from: "03", to: "06"}`

To resume mid-part, re-send the same part file. Each part starts from the first incomplete
batch in `apps/automate/IMPLEMENTATION_STATUS.md`.
