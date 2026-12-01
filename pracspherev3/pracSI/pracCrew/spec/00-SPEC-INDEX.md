# PracCrew Specification Index

Status: **v0.1** (2026-11-20) - Scope root: `pracSI/pracCrew/`

This folder is the implementation contract for PracCrew. The README states intent; these files define behaviour,
boundaries, APIs and acceptance criteria. Shared rules: repo-root `CLAUDE.md`, `PLATFORM-CONTRACTS.md`,
`pracSI/CLAUDE.md` and `pracSI/SUITE-CONTRACTS.md`.

## 1. How to read
- **Normative language.** MUST / MUST NOT / SHOULD / MAY follow RFC 2119.
- **Requirement IDs.** `REG-` crew registry, `ASG-` assignments and checklist, `RUN-` the work loop, `REQ-` "Needs you",
  `REV-` review, `OPS-` dashboard, settings and kill switch, `INT-` integrations, `AUD-` audit and events, `SEC-` security
  and agent safety, `NFR-` non-functional.
- **Status labels.** **B** Built (implemented and tested), **P** Partial (implemented with a stated gap), **PL** Planned.

## 2. Files
| File | Content |
|---|---|
| 01-PRODUCT-OVERVIEW | purpose, scope, out of scope, personas, boundaries with other apps |
| 02-FUNCTIONAL-REQUIREMENTS | requirements by ID with status |
| 03-DATA-MODEL | tables, statuses, JSON shapes (columns are generated in `docs/data-model.md`) |
| 04-API-SURFACE | endpoint groups and levels (full list generated in `docs/api-reference.md`) |
| 05-AGENT-SAFETY-RULES | the work loop, built-in tools, safety rules for autonomous agents |
| 06-INTEGRATIONS | PracAuth, PracHub, pracMCP, pracAI, PracWorkOS, MCP (contract 9) |
| 07-NON-FUNCTIONAL | performance on CPU-only hardware, security, operations, locale |
| 08-ACCEPTANCE-CRITERIA | testable statements mapped to requirement IDs and tests |
| 09-OPEN-QUESTIONS | undecided points with the default in force |

## 3. Invariants (never relax)
1. Nothing changes in another app without a person's approval of the exact arguments of that change.
2. Captcha, OTP, DSC, final submit and payments are human steps; no crew member performs them.
3. A crew member acts only through its own pracMCP connection, signed in by its supervisor, and is audited as itself.
4. Model calls go only through pracMCP's relay to pracAI (its local model, or an API model pracAI's routing allows for the class); PracCrew never calls a model provider.
5. Work is a checklist: any order, done = green, "n / total done"; the only locks are evidence and maker-checker.
6. The supervisor does not review the member's own work unless the firm's setting allows it.
7. The connection key is never returned, logged, exported or shown in an error.
