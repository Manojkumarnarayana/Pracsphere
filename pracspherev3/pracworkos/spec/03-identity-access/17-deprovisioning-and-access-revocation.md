# Deprovisioning & Access Revocation

## Purpose

Access must be safely removable.

## User Suspension

Suspension should prevent new authenticated use while preserving historical attribution.

## User Removal

Removing a user from a workspace should:

- end workspace access,
- preserve historical ownership/audit records,
- trigger reassignment workflows where required.

## Disabled Account

A disabled account must not authenticate.

## Session Revocation

Security-sensitive deprovisioning should revoke active sessions.

## Ownership Handling

Before removing a user, the system may require handling:

- open Jobs
- open Tasks
- owned Projects
- pending Approvals
- client responsibilities
- scheduled automation ownership

## Audit

Access revocation must be recorded.
