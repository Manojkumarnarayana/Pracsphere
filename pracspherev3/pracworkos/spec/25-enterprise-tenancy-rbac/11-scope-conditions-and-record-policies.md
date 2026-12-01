# Scope Conditions & Record Policies

Status: Approved (SPEC-031, approved 2026-09-26)

## Purpose

Defines the attribute-based part of authorization: how scope conditions are evaluated against a record, and which record-level policies can narrow access. Extends `spec/03-identity-access/07-access-scope-model.md` and `09-record-level-access.md`.

## Record Attributes Used By Authorization

Every canonical record exposes (directly or through its domain service) the following authorization attributes:

| Attribute | Source |
|---|---|
| organization_id | column, mandatory |
| workspace_id | column where workspace-scoped |
| owner_id | `owner_id` / `created_by` per domain rule |
| assignee_ids | assignee, participants, approvers per domain rule |
| team_ids | team_id, assignee teams |
| subject_user_id | the person the record is *about* (health, family member, personal) |
| client_id | Office records linked to a client (for guest/client access) |
| classification | INTERNAL, CONFIDENTIAL, RESTRICTED (`spec/22-security-privacy-audit-compliance/04-data-classification.md`) |
| state | lifecycle status |
| restrictions | explicit deny rows |

Domain services must provide an `authorization_attributes(record)` projection so the policy engine is domain-agnostic.

## Scope Condition Semantics

| Condition | Record matches when |
|---|---|
| SELF | principal is owner_id **or** subject_user_id **or** created_by (per domain, subject takes precedence for health/family) |
| ASSIGNED | SELF **or** principal in assignee_ids **or** principal is an approver/participant |
| TEAM | ASSIGNED **or** any of principal's ACTIVE team memberships intersects team_ids |
| WORKSPACE | record.workspace_id is one of the principal's ACTIVE workspace memberships in the organization |
| ORGANIZATION | record.organization_id equals the context organization |

Conditions are cumulative (each includes the previous). For create operations the condition is checked against the *target* container (workspace/team) rather than a record.

## Guest / Client Condition

For GUEST memberships and client-portal users the only conditions are SELF and explicit shares, plus a **CLIENT** predicate for Office: a guest linked to `client_id` may read records whose `client_id` matches and whose `client_visible = true`. Internal notes, internal comments, staff workload and internal documents are never client-visible (`spec/03-identity-access/11-external-and-client-access.md`).

## Classification Policy

| Classification | Additional requirement |
|---|---|
| INTERNAL | none |
| CONFIDENTIAL | principal must have ACTIVE workspace membership (shares allowed) |
| RESTRICTED | principal must hold `<namespace>.restricted.read` for that domain (for example `legal.restricted.read`, `banking.restricted.read`) **and** step-up within the organization's `restricted_step_up_minutes`; previews, notifications and search snippets show title only |

Records can only be reclassified upward by contributors; downward reclassification requires `<namespace>.classification.manage` and is audited.

## State Policies

Lifecycle transitions are authorized as `TRANSITION(from, to)`:

- the domain state machine decides validity,
- the policy engine requires the transition's permission (for example `office.service_ticket.resolve`),
- terminal states (closed, archived, purged) reject WRITE unless the principal holds `*.reopen` or `*.restore`.

## Explicit Restrictions

`record_access_restrictions` rows deny listed permissions for a principal or team on one record, with reason and optional expiry. Typical uses:

- conflict-of-interest walls in Legal,
- HR/health confidentiality inside a workspace,
- temporary lock during investigation.

Creating a restriction requires `<namespace>.restriction.manage` and is audited; the restricted principal is not notified when the record is RESTRICTED.

## Sensitive Domain Defaults

| Workspace type | Default member condition | Notes |
|---|---|---|
| Office | WORKSPACE read, TEAM update | client-visible flag governs guests |
| Personal | SELF | sharing explicit |
| Health & Medical | SELF (subject) | family carers via explicit share or family role with `health.dependant.read` |
| Finance, Banking | SELF | joint access via share; statements RESTRICTED |
| Legal & Compliance | TEAM | matter-level restrictions common |
| Family | SELF + household members per `family.member.read` | dependants protected |
| Assets & Property, Learning, Travel | WORKSPACE | |

Workspace administrators may narrow these defaults per module; they may widen them only if the organization policy `allow_widened_sensitive_defaults` is enabled.

## Search, Notifications, Previews

The visibility predicate produced by steps 1–7 of `10-authorization-policy-and-precedence.md` is embedded in search access vectors and re-checked at render time for notifications, activity feeds, relationship previews and autocomplete. Records the principal cannot read at least at title level are omitted entirely; RESTRICTED records show title and record type only.

## Acceptance Criteria

- authorization attributes per record are normative,
- scope condition semantics are precise and cumulative,
- guest/client predicate is defined,
- classification and state policies are defined,
- explicit restrictions are defined,
- sensitive-domain defaults are tabulated.
