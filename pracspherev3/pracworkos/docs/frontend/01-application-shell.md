# Web Application Shell

## Technology

The PracWorkOS web frontend uses React + Vite + TypeScript.

## Shell Responsibilities

The shell handles:

- top bar,
- sidebar,
- active workspace,
- workspace module navigation,
- routing outlet,
- global overlays,
- command palette,
- quick create,
- responsive layout,
- loading/error boundaries.

## Shell Non-Responsibilities

The shell should not own business records.

It should not contain duplicate business logic from the backend.

## Desktop Navigation

Use the specification under:

`spec/01-shell-navigation/`

as the canonical requirement source.
