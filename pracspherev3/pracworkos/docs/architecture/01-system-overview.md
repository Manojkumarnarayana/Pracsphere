# System Overview

PracWorkOS is designed as a three-part application:

1. Python/FastAPI backend
2. React + Vite + TypeScript web frontend
3. React Native + Expo + TypeScript mobile frontend

## Core Architecture

```text
React + Vite Web
        |
        | REST / OpenAPI
        v
Python + FastAPI Backend
        |
        +-- PostgreSQL
        +-- Redis
        +-- Background Workers
        +-- Scheduler
        +-- File/Object Storage
        +-- Notifications
        +-- Automation Engine
        ^
        | REST / OpenAPI
        |
React Native + Expo
```

## Authority

The backend is authoritative for:

- business rules,
- validation,
- permissions,
- lifecycle transitions,
- automation execution,
- data persistence.

The frontends are clients of the backend.

## API Contract

FastAPI OpenAPI output is the planned canonical machine-readable API contract.

TypeScript clients should be generated from OpenAPI rather than manually duplicated where practical.
