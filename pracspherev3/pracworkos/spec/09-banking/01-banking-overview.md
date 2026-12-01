# Banking Workspace Overview

## Purpose

The Banking workspace manages bank-centric records and operations such as accounts, statements, cards, transfers, mandates, reconciliations and bank documents.

## Core Areas

- Overview
- Bank Accounts
- Statements
- Statement Imports
- Transactions
- Cards
- Transfers
- Beneficiaries / Payees
- Standing Instructions
- Mandates / Auto-Debits
- Cheques
- Deposits
- Bank Charges & Fees
- Interest
- Reconciliation
- Alerts
- Banking Documents
- Bank Contacts
- Reports
- Activity
- Settings

## Banking vs Finance

Banking owns bank-specific operational data.

Finance owns financial planning and financial analysis.

Example:

```text
Bank Statement Transaction
      |
      v
Banking Transaction
      |
      +--> may link/sync to Finance Transaction
```

Canonical ownership must be explicit to prevent double counting.

## Security Principle

Banking data is sensitive.

The workspace must be private by default and protected through strict backend authorization.
