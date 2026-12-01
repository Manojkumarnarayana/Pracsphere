# Browser Support

## Initial Support

Target current stable releases of major evergreen browsers:

- Chrome
- Edge
- Firefox
- Safari

Exact support window may be defined as:

- current and previous major versions

depending on release policy.

## Unsupported Browsers

Unsupported browsers should fail gracefully where possible.

## Acceptance Criteria

- browser support policy is published,
- critical flows are tested on supported engines,
- no dependency knowingly requires unsupported browser features without fallback.
