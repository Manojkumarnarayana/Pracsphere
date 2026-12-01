# CORS, CSRF & Browser Security

## CORS

Allow only approved web origins.

Do not use unrestricted wildcard origins with credentialed requests.

## CSRF

If cookie-based authentication is used, apply appropriate CSRF protections.

## Headers

Adopt security headers as appropriate at application/proxy layers.

## Rule

CORS is not authorization.

Backend authorization remains mandatory.

## Acceptance Criteria

- allowed origins are environment-configured,
- credentialed CORS is restricted,
- CSRF design matches auth model,
- security headers are documented.
