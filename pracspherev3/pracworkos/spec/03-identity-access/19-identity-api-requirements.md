# Identity API Requirements

## API Areas

Potential API resources include:

- current user
- users
- invitations
- sessions
- teams
- team memberships
- roles
- permissions
- role assignments
- workspace memberships
- shares

## Current User Endpoint

The client needs a reliable endpoint returning:

- user identity
- status
- profile
- effective workspace memberships
- effective high-level capabilities needed to render navigation safely

## Permission Checks

Do not require the frontend to reconstruct the entire authorization graph.

The backend should expose useful effective capability information while remaining authoritative.

## Errors

Identity/access APIs should use consistent problem details for:

- unauthenticated
- forbidden
- invitation expired
- user disabled
- membership inactive
- conflict
- invalid role assignment.
