# Learning & Travel Data Operations

## Learning

Do not infer intelligence or ability from:

- course progress,
- assessment scores,
- study time,
- reading progress,
- self-entered skill levels.

These are descriptive records only.

Certification documents must remain in the shared Documents platform.

## Travel documents

Do not expose full travel document identifiers in routine logs, global previews or notifications.

Use masked metadata and canonical Document references.

## Booking data

Avoid operational logging of:

- booking references,
- accommodation addresses,
- traveler document IDs,
- insurance policy references.

## Visa / entry requirements

Every requirement record should retain a source reference and checked date where known.

Do not present a stored requirement as a guarantee of visa eligibility or border entry.

## Finance mapping

Travel Budget is planning.

Travel Finance references point to canonical Finance Transactions.

Do not double-count the Travel reference as another economic event.

## Timeline

Trip, itinerary, transport and accommodation times should preserve explicit timezone-aware timestamps wherever known.
