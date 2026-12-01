# PracWorkOS Product Vision

## Vision

PracWorkOS is a unified operating system for managing work and life from one application.

It brings together:

- work,
- projects,
- service delivery,
- tickets,
- jobs,
- tasks and todos,
- recurring work,
- approvals,
- calendars,
- notifications,
- documents,
- office operations,
- personal planning,
- health and medical tracking,
- finance,
- banking,
- legal and compliance,
- family,
- assets and property,
- learning,
- travel,
- reporting,
- automation,
- and cross-workspace activity.

The product should feel like one coherent system rather than a collection of disconnected applications.

## Product Goal

A user should be able to answer, from one place:

- What do I need to do?
- What is due today?
- What is overdue?
- What is waiting on someone else?
- What projects and service requests are active?
- What recurring work is coming up?
- What approvals need action?
- What documents belong to this work?
- What is happening across my office, personal, finance, health, family and other workspaces?
- What changed recently?
- What requires attention next?

## Core Design Principle

PracWorkOS aggregates information without duplicating authoritative records.

Examples:

- A Job remains a Job even when it appears in My Work, Today, Calendar or Home.
- A Service Ticket remains the authoritative case/request record even when shown in Notifications.
- A Calendar event can reference a Job deadline without becoming the Job itself.
- Starred references existing records rather than creating copies.
- My Work and Today are aggregation surfaces, not separate record owners.

## Product Platforms

PracWorkOS is planned as:

- Python/FastAPI backend,
- React + Vite + TypeScript web frontend,
- React Native + Expo + TypeScript mobile application,
- PostgreSQL primary database,
- Redis for cache/queues/coordination,
- OpenAPI as the shared API contract.

Both web and mobile clients consume the same backend services and business rules.
