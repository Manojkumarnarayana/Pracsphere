# Secure Coding Guide

## Every Feature Review

Check:

- authentication requirement,
- permission requirement,
- tenant/workspace scope,
- input validation,
- output masking,
- sensitive logging,
- file handling,
- external URLs/requests,
- secrets,
- concurrency,
- audit/event needs.

## Avoid

- direct SQL with untrusted interpolation,
- unvalidated redirects,
- arbitrary HTML rendering,
- trusting client-provided ownership/workspace,
- direct object access without authorization,
- logging request bodies indiscriminately.
