# Money & Numeric Data

## Money

Money must never be stored or processed using binary floating-point values.

Recommended model:

- amount as Decimal / fixed precision numeric
- currency as ISO 4217 currency code

Examples:

```text
amount = 1250.50
currency = INR
```

## Percentages

Percentages should have explicit unit/meaning.

Avoid ambiguous values such as `15` when the field might mean `15%` or `0.15`.

## Quantities

Measurements should store:

- numeric value,
- unit where required.

## Exchange Rates

Exchange rates must record:

- source currency,
- target currency,
- rate,
- effective timestamp/date,
- source/provider if relevant.
