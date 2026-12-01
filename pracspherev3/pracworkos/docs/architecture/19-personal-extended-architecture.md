# Personal Extended Architecture

## Domains

```text
Personal Learning
Travel Plans
Personal Finance
Contacts
Important Dates
```

## Boundary Strategy

These modules provide lightweight convenience inside Personal.

Advanced workflows remain in:

- Learning
- Travel
- Finance

## Relationship Examples

```text
Learning -> Goal -> Task
Travel Plan -> Task/List/File/Expense
Contact -> Important Date
Savings Target -> Goal
Important Date -> Reminder -> Calendar/Today
```

## Backend Authority

The backend owns:

- privacy
- date/recurrence validation
- monetary precision
- duplicate-contact checks
- relationship integrity.
