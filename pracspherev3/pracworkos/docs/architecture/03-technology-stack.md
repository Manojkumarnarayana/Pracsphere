# Technology Stack

## Backend

Planned baseline:

- Python 3.13+
- FastAPI
- Pydantic v2
- SQLAlchemy 2
- Alembic
- PostgreSQL
- Redis
- Pytest
- Ruff
- type checking with mypy or Pyright

Background-worker and scheduler selection remains an explicit later decision.

## Web Frontend

- React
- Vite
- TypeScript
- React Router
- TanStack Query
- Zustand
- Ant Design where appropriate
- Tailwind CSS where adopted
- Zod
- React Hook Form
- Axios or generated OpenAPI client

## Mobile Frontend

- React Native
- Expo
- TypeScript
- Expo Router
- TanStack Query
- Zustand
- secure device storage where needed
- push notifications where supported

## Data

- PostgreSQL is the source of truth for relational application data.
- Redis is intended for caching, coordination, queues and locks where required.
- Files should use managed object storage rather than database blobs unless explicitly justified.

## API

REST/OpenAPI is the initial contract strategy.
