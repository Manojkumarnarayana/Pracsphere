# Finance Permissions & Privacy

## Default

Finance is private by default.

## Candidate Permissions

```text
finance.read
finance.manage

transaction.read
transaction.create
transaction.update
transaction.reconcile
transaction.import
transaction.export

budget.read
budget.create
budget.update

investment.read
investment.create
investment.update

loan.read
loan.create
loan.update

bill.read
bill.create
bill.update
bill.mark_paid

finance_goal.read
finance_goal.create
finance_goal.update

net_worth.read
asset.read
asset.update
liability.read
liability.update

finance_document.read
finance_document.upload
finance_document.download
```

## Sensitive Data

Financial values, account references and documents require protected display.

## Privileged Access

Administrative/support access to Finance content should be restricted and auditable.
