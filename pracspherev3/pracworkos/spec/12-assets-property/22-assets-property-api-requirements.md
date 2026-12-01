# Assets & Property API Requirements

## Resource Areas

Potential APIs include:

- properties
- vehicles
- equipment/appliances
- valuables
- ownership
- acquisition/disposal
- valuations
- maintenance
- insurance
- taxes/charges
- loan/lien references
- tenancy/lease references
- utilities/services
- documents
- warranties
- reminders
- timeline/activity
- reports

## Monetary Fields

Use decimal/fixed precision and explicit currency.

## Ownership

Ownership updates should preserve history.

## Valuations

Valuation APIs should expose source/date/method.

## Cross-Workspace References

Finance, Legal and Family links must be permission-checked.

## Errors

Use structured errors for:

- invalid ownership percentage
- invalid valuation date
- invalid currency
- inaccessible linked record
- expired/archived asset mutation
- conflicting disposal status.
