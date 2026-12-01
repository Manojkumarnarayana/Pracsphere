# Final System Architecture Summary

## Product Architecture

```text
Web Frontend                  Mobile App
React + Vite + TS             React Native + Expo + TS
        \                         /
         \                       /
          +------ OpenAPI ------+
                   |
                   v
             FastAPI Backend
                   |
        +----------+----------+
        |          |          |
        v          v          v
   PostgreSQL    Redis    Object Storage
        |
        +--> Domain Events / Outbox
                   |
             Workers / Scheduler
```

## Domain Architecture

```text
Router -> Service -> Repository -> PostgreSQL
```

## Core Platform Services

- Identity & Access
- Documents
- Relationships
- Search
- Notifications
- Automation
- Reporting
- Audit/Security
- Background Jobs

## Canonical Ownership

Each domain owns its canonical records.

Cross-module consumers link or call domain services rather than duplicating ownership.
