# Banking API Resources

Potential resource families:

```text
/banking/accounts
/banking/statements
/banking/imports
/banking/transactions
/banking/cards
/banking/transfers
/banking/beneficiaries
/banking/mandates
/banking/cheques
/banking/deposits
/banking/charges
/banking/interest
/banking/reconciliation
/banking/alerts
/banking/documents
/banking/contacts
/banking/reports
/banking/activity
```

Final routes follow the canonical API specification.

## Important

- sensitive identifiers are masked,
- statement imports are idempotent,
- reconciliation is backend-authoritative,
- Finance linkage must prevent duplicate economic events.
