# Web Application Security

## XSS

Controls:

- React escaping by default,
- sanitize intentionally rendered HTML,
- avoid unsafe HTML APIs,
- CSP where appropriate.

## CSRF

Apply protections matching authentication model.

## Clickjacking

Use appropriate frame restrictions.

## Content Security Policy

Adopt CSP suitable to actual frontend dependencies.

## CORS

Allow only approved origins.

## Local Storage

Do not store high-value secrets in insecure browser storage where avoidable.

## Acceptance Criteria

- XSS risks are controlled,
- CSRF is addressed,
- framing policy exists,
- CORS is restricted,
- client-side secret storage is minimized.
