# 01 - Product overview

## Purpose
The firm runs with two people and a growing share of routine work done by AI. PracCrew gives that AI a place to work
that a professional practice can trust: named crew members with a role, limits and a supervisor; assignments with a
client, a purpose, a checklist and evidence; a single "Needs you" inbox for every question and approval; and a review
of every result by a person other than the supervisor.

## Personas
| Persona | PracAuth level | Does |
|---|---|---|
| Partner / admin (Sai) | admin | sets up crew members and their connections, settings, kill switch |
| Manager / reviewer | manager | approves changes, confirms splits, raises limits, reviews finished work, pauses the crew |
| Staff / front desk | member | gives work, answers questions, does human steps, adds guidance and evidence |
| Observer | viewer | reads everything in the firm |

## Scope (v0.1)
- Crew registry with six role templates (Crew Lead, ROC, GST, TDS, Income-tax, Drafting) and Custom.
- Assignments for one to twenty PracHub parties with purpose, data class, optional PracWorkOS job and due date.
- The unattended work loop: tools from pracMCP, pracAI's local model, built-in tools for the checklist, notes, questions,
  human steps, finishing and (Crew Lead) proposing a split.
- "Needs you": questions, write approvals, connection sign-ins, unknown write outcomes, human steps, limits, splits,
  upstream outages.
- Review (accept / return with feedback), dashboard, firm settings, kill switch, activity log, JSON import / export.
- Read-only MCP tools of PracCrew for other agents.

## Out of scope (v0.1)
- Scheduled or recurring assignments, triggers from PracWorkOS events, notifications by e-mail or PracChat.
- Writing back to PracWorkOS checklists (PracWorkOS offers read tools only); the crew links to the job instead.
- Moving connection keys into PracSIVault (Q-03), parallel model rounds, evaluation UI.

## Boundaries with other apps
- **pracMCP** is the only door to tools and the model; PracCrew never calls an app or a model directly.
- **pracAI** owns model routing, consent and purpose checks; PracCrew passes `purpose` and `party_ids` each round.
- **PracWorkOS** owns jobs; **PracROC**, **PracGST**, **PracDraftDesk** and the rest own their records.
- **PracHub** is the party master; PracCrew keeps snapshots only.
- **PracSIVault** keeps portal passwords; crew members never handle them (sign-in tools are human steps).
