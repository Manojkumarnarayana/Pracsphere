# Batch 40 — Financial Reporting Snapshots & Certified Close Packs

## Objective

Provide immutable financial-report evidence and auditable period-close reporting packs without turning PracPulse into a second accounting ledger or embedding document rendering into the accounting service.

## Persistent evidence

Migration `024_pulse_report_snapshots.sql` adds `pulse_report_snapshots`.

A snapshot records:

- organisation and legal entity;
- snapshot type: `statement_report` or `close_pack`;
- statement layout/version when applicable;
- close run when applicable;
- complete immutable report payload;
- requested export formats;
- SHA-256 content hash;
- creator and generation timestamp;
- optional certification actor, timestamp and note.

The stored JSON is the authoritative export payload. External PDF/XLSX renderers consume this payload later; they do not recalculate financial values.

## Statement snapshots

`POST /api/v1/pulse/report-snapshots`

Generates a Batch 39 statement pack and freezes that pack into immutable evidence.

Supported requested formats:

- `json`
- `pdf`
- `xlsx`

JSON is immediately represented by the stored payload. PDF/XLSX requests are marked `pending_renderer`; rendering infrastructure is deliberately separated from accounting/report generation.

## Close packs

`POST /api/v1/pulse/close-packs`

A close pack can only be generated when:

1. the referenced PracClose run is `closed`;
2. all selected layouts belong to the same legal entity;
3. ledger integrity is balanced;
4. balance-sheet integrity is balanced.

The payload freezes:

- period identity and dates;
- hard-close status;
- close-run maker/checker evidence;
- close readiness evidence;
- financial integrity checks;
- selected statement packs and exact layout versions;
- requested export formats.

P&L layouts use the close period start/end dates. Balance-sheet layouts use the close period end date.

## Certification

`POST /api/v1/pulse/report-snapshots/{snapshot_id}/certify`

Only close-pack snapshots may be certified.

Certification requires:

- the linked close run remains completed;
- stored ledger integrity is true;
- stored balance-sheet integrity is true;
- the caller has `close.approve`.

Certification records actor, timestamp and note. Certification does not modify the frozen financial payload.

## History and retrieval

- `GET /api/v1/pulse/report-snapshots?legal_entity_id=...`
- `GET /api/v1/pulse/report-snapshots/{snapshot_id}`

History may be filtered by snapshot type.

The central authorization resolver derives legal-entity scope from snapshot IDs for retrieval and certification.

## Security

Snapshot creation requires `pulse.manage`.

Snapshot read/history requires `pulse.view`.

Close-pack certification requires `close.approve`.

Write payloads explicitly declare `legal_entity_id`, and services validate the referenced layout or close run belongs to that entity.

## Accounting boundary

No snapshot is used to calculate live books.

No snapshot can post accounting entries.

All figures are generated from posted PracLedger journals through the existing reporting engine before they are frozen.

## Acceptance

Batch 40 is accepted when:

1. statement reports can be frozen with exact layout/version evidence;
2. completed close runs can produce immutable close-pack payloads;
3. incomplete closes or failed integrity states cannot create close packs;
4. close packs can be certified only by an authorized close approver;
5. export requests are historically visible without recalculating the report;
6. PDF/XLSX rendering can be implemented independently from accounting calculations.
