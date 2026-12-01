# Assets & Property Data Operations

## Ownership

Do not infer ownership from possession.

Keep:

- ownership interests,
- possession/custody labels

as separate facts.

## Valuations

Do not overwrite a historical valuation to make it current.

Append a new valuation with:

- valuation date,
- amount/currency,
- source.

Correct a bad valuation through a traceable correction process rather than silent history rewriting.

## Disposal

Before disposal:

1. verify the asset,
2. verify disposal date is not before acquisition,
3. preserve acquisition history,
4. record disposal value/currency only when known,
5. do not fabricate Finance transactions.

## Finance mapping

If an Assets record references a Finance Transaction, do not count both as separate economic events.

## Legal mapping

A tenancy, lease, loan/lien or mortgage reference does not replace the Legal & Compliance source record.

## Documents

Do not store raw files in asset tables.

Use canonical shared Documents IDs.

## Sensitive metadata

Avoid routine logging of:

- full property addresses,
- registration identifiers,
- chassis/VIN,
- serial numbers,
- valuations,
- ownership shares,
- policy numbers,
- loan/lien references,
- tenant/counterparty details,
- utility account numbers.

Prefer record IDs and error codes in operational logs.
