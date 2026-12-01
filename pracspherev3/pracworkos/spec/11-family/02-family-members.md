# Family Members

## Purpose

Family Members stores the people included in the user's Family workspace.

## Core Fields

- id
- workspace_id
- display_name
- relationship
- date_of_birth
- gender where user chooses to record it
- contact_id where applicable
- user_account_id where applicable
- dependant flag
- guardian/responsible_person references
- status
- notes
- created_at
- updated_at

## Relationship Examples

- Spouse
- Child
- Parent
- Sibling
- Grandparent
- Dependant
- Guardian
- Other

## Status

Potential:

- Active
- Dependant
- Away
- Inactive
- Archived

## Linked Account

A Family Member may optionally map to a PracWorkOS user account.

A family member record must still remain distinct from authentication identity.

## Dependants

Dependants may have limited/no direct system access.

Access is controlled through guardian/responsible-user rules.

## Acceptance Criteria

- family member identity is explicit,
- relation to user is supported,
- dependants are supported,
- optional user-account mapping is supported,
- member history is preserved.
