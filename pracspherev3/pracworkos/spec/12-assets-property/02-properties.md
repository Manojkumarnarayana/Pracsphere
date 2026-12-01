# Properties

## Purpose

Properties tracks real-estate assets owned, co-owned, leased, occupied or otherwise managed by the user.

## Property Types

Potential:

- Apartment
- House
- Villa
- Plot / Land
- Commercial Unit
- Office
- Shop
- Agricultural Land
- Warehouse
- Other

## Core Fields

- id
- workspace_id
- property_name
- property_type
- address
- locality
- city
- state/region
- country
- postal_code
- survey / plot / unit / door reference
- built_up_area
- land_area
- area_unit
- possession_status
- ownership_status
- acquisition_date
- acquisition_value
- currency
- current_estimated_value
- valuation_date
- status
- notes
- created_at
- updated_at

## Status

Potential:

- Planned
- Under Purchase
- Owned
- Occupied
- Rented Out
- Vacant
- Under Sale
- Sold
- Archived

## Acceptance Criteria

- multiple property types are supported,
- ownership/possession are distinct,
- area units are explicit,
- acquisition/current values are date-aware,
- related documents and obligations can link,
- sold properties remain in history.
