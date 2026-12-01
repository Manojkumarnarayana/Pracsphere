# Assets & Property Architecture

## Core Domains

```text
Properties
Vehicles
Equipment / Appliances
Valuables
Ownership
Acquisition / Disposal
Valuations
Maintenance
Insurance
Taxes / Charges
Loans / Liens References
Tenancy / Lease References
Utilities
Documents
Warranties
Timeline
Reports
```

## Cross-Workspace Model

```text
Asset
  ├── Finance -> cost/value/payment/loan references
  ├── Legal -> title/contracts/disputes
  ├── Family -> shared household references
  └── Documents -> common file platform
```

## Backend Authority

The backend owns:

- ownership history,
- valuation lineage,
- monetary precision,
- lifecycle transitions,
- cross-workspace authorization,
- activity generation.
