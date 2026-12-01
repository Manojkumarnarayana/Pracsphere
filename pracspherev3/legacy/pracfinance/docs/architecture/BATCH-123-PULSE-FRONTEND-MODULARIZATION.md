# Batch 123 — PracPulse Frontend Modularization

## Purpose

Batch 123 fixes APP-14 **GAP-FE-02** by removing PracPulse's single-render-surface architecture and introducing explicit feature boundaries.

## Feature structure

`apps/pulse/src/features/` now contains:

- `statements/`
  - Statement views
  - Ledger drill-down drawer
- `analytics/`
  - Dashboard/KPI rendering
  - Comparison
  - Ratio library
- `packs/`
  - Reporting pack and close-pack rendering boundary
- `sharing/`
  - Controlled share rendering boundary
- `distribution/`
  - Distribution and schedule rendering boundary
- `governance/`
  - Generic governance case-register entry point

## App responsibility

`App.tsx` remains responsible for:

- authenticated API orchestration;
- entity/period selection;
- data loading;
- action callbacks;
- feature composition.

Feature-specific rendering is no longer concentrated exclusively in App.

## Governance consolidation

The old Reporting page still contained a very large collection of per-layer notification-governance tables even after Batch 114 introduced the generic Governance Case Register.

Batch 123 removes that duplicate legacy rendering from Reporting.

Users now enter notification governance through the dedicated Governance workspace, while distribution/delivery controls remain under Distribution.

This reduces `App.tsx` from roughly 287k to roughly 162k characters in the stacked branch and removes about 125k characters of duplicated governance presentation.

## Behaviour preservation

No backend API, database schema, accounting, close, distribution, notification, or governance lifecycle semantics change in this batch.

Existing state/action orchestration remains in App so the extraction does not alter network behavior.

## Migration

None.

## Validation

The Pulse build remains `tsc -b && vite build`.

GitHub Actions is still the authoritative build gate. No merge is permitted unless that gate actually executes its steps.
