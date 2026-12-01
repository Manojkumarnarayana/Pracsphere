# Cross-Module Linking Overview

## Purpose

PracWorkOS contains many independently owned record types across multiple workspaces.

Cross-module linking allows those records to reference one another without duplicating ownership or creating shadow copies.

## Core Principle

Every business record has one canonical owner.

Other modules may:

- reference it,
- summarize it,
- display a safe preview,
- subscribe to events,
- create derived views,
- create explicit relationship records.

Other modules must not silently clone or independently mutate the source record.

## Examples

```text
Office Service Ticket
   -> linked Client
   -> linked Documents
   -> linked Legal Matter
   -> linked Finance Expense
```

```text
Property
   -> linked Finance Loan
   -> linked Legal Contract
   -> linked Family reference
```

```text
Travel Trip
   -> linked Finance Transactions
   -> linked Documents
   -> linked Contacts
```

## Goals

Cross-module architecture must provide:

- stable references,
- typed relationships,
- permission-safe previews,
- bidirectional navigation,
- auditable linking,
- safe unlinking,
- no accidental ownership transfer,
- no double counting,
- no privacy leakage.
