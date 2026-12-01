# Domain Events

## Purpose

Domain Events describe meaningful facts that have already occurred.

Examples:

- TaskCreated
- TaskCompleted
- ServiceTicketCreated
- ServiceTicketSLABreached
- PaymentDue
- AppointmentScheduled
- FilingSubmitted
- DocumentExpiryUpcoming
- TripCreated
- SubscriptionRenewalDue

## Event Naming

Use stable event names.

Recommended pattern:

```text
DomainEntityPastTenseAction
```

Examples:

```text
OfficeServiceTicketCreated
FinanceBillPaid
BankingStatementImported
LegalFilingAcknowledged
```

## Event Ownership

The domain that owns the canonical record owns the event definition.

## Facts, Not Commands

Events say what happened.

Bad:

```text
SendReminderToUser
```

Good:

```text
InvoiceDueDateApproaching
```

## Immutability

Published event facts should be treated as immutable.

Corrections should emit compensating/correction events where necessary.

## Acceptance Criteria

- events represent completed facts,
- ownership is explicit,
- names are stable,
- events are immutable after publication,
- event definitions are documented.
