# Document Metadata

## Common Metadata

Potential:

- title
- description
- document_type
- category
- tags
- issue_date
- expiry_date
- issuer
- reference_number
- language
- source
- notes

## Type-Specific Metadata

Examples:

Invoice:
- invoice_number
- invoice_date
- amount
- currency

Identity:
- issuing_authority
- issue_date
- expiry_date
- masked_reference

## Rules

- high-value metadata should use typed relational columns when widely queried,
- extensible metadata may use validated JSONB,
- metadata schemas should be versioned when necessary.

## Acceptance Criteria

- common metadata is standardized,
- type-specific metadata is validated,
- arbitrary unbounded metadata is avoided.
