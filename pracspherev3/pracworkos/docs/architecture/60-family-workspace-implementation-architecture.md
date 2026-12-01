# Family Workspace Implementation Architecture

PW-019 implements Family as a coordination workspace rather than a duplicate system of record for Health, Finance, Assets, Documents or Tasks.

## Family Members

A Family Member is a family-domain profile.

It can optionally reference a platform user through `linked_user_id`, but that link never grants workspace access.

Workspace access still requires explicit Identity & Access membership and permissions.

Member flags:

- dependant,
- minor.

Generic reference previews use a neutral `Family member` title for minors/dependants.

## Households

Households group Family Members.

Household membership does not create authentication or authorization rights.

## Shared Tasks

Family Shared Tasks are references to canonical Task/work records.

Fields include:

- canonical record type,
- canonical record ID,
- optional Family Member assignment context,
- due time,
- status label.

Family does not clone or mutate source task ownership.

## Important Dates

Important Dates support:

- one-time,
- annual recurrence.

For annual 29-Feb dates:

- leap year -> 29-Feb,
- non-leap year -> 28-Feb.

The stored source date remains unchanged.

## Education

Education records are lightweight coordination records associated with Family Members.

Advanced learning ownership remains in the Learning workspace where applicable.

## Health References

Family Health stores only:

- Family Member,
- source record type,
- source record ID,
- bounded safe summary.

Detailed medical information remains owned by Health & Medical.

Family Health does not duplicate diagnoses, lab values or medication data.

## Documents

Family Documents reference the common canonical Documents platform.

Sensitive identity or medical documents should remain protected by source permissions and minimum-preview rules.

## Expenses & Contributions

Family Contributions provide family attribution/coordination context.

If `finance_transaction_id` is populated, Finance owns the canonical economic event.

The Family record must not be counted as a second transaction.

## Shopping / Shared Lists

Family Lists are lightweight coordination records and can contain list items and optional Family Member assignments.

## Family Events

Family-native events are valid canonical Family records and feed Global Today/Calendar.

## Emergency Information

Emergency information is restricted Family data.

Generic references never expose phone numbers or emergency notes.

## Care & Responsibilities

Care/Responsibility records support:

- optional Family Member,
- optional assigned platform user,
- due time,
- cadence,
- lifecycle status.

Assigning a user does not alter workspace permissions.

## Asset References

Family Asset References point to canonical Assets & Property records.

Family does not duplicate property/vehicle/equipment ownership records.

## Notes & Reminders

Family Notes remain private Family records.

Family Reminders feed Global Today/Calendar with permission-safe references.

## Global Productivity

Global Today/Calendar integrates:

- Family Events,
- Family Reminders,
- Care Responsibilities,
- Shared Task references,
- Important Dates.

All references are permission-checked and use minimized previews.
