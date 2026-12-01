# Ownership & Co-Ownership

## Purpose

Ownership records who legally or beneficially owns an asset and in what proportion.

## Core Fields

- id
- asset_type
- asset_id
- owner_type
- owner_reference
- ownership_percent
- ownership_start_date
- ownership_end_date
- ownership_basis
- document_reference
- notes

## Owner Types

Potential:

- Self
- Family Member
- Organization
- Trust
- Other Person
- Other Entity

## Rules

- ownership percentages should be validated where a total is expected,
- possession/use does not imply ownership,
- ownership changes should create history rather than overwrite prior records,
- legal ownership documents should link through Documents/Legal.

## Acceptance Criteria

- multiple owners are supported,
- ownership percentages are supported,
- start/end history is preserved,
- ownership and possession are distinct.
