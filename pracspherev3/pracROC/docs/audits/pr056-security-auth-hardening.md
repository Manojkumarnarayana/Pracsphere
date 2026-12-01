# PracROC PR-056 Security & Authentication Audit

Generated: 2026-10-31T15:15:16.381972+00:00

Overall status: **PASS_WITH_REVIEW**

## Severity Summary

- Critical: 0
- High: 0
- Medium: 0
- Low: 16
- Info: 19

## Inventory

- Auth/security source files: 81
- Mutating API modules: 63
- Token-related files: 45
- Password-related files: 24

## Findings

### INFO - TENANT_IDENTITY

Path: `backend/app/api/v1/auth.py`

Tenant-context exemption applied; replacement control verified.

Evidence: `Identity endpoints run before a tenant is selected. Login, refresh, logout, the sign-in mode (auth config), the PracAuth MFA ticket exchange, password reset and invitation lookup/acceptance are public by design (an invitation acts only on the tenant named by its hashed one-time token); every other route must authenticate the caller and act only on that caller.`

### INFO - TENANT_IDENTITY

Path: `backend/app/api/v1/integration_api.py`

Tenant-context exemption applied; replacement control verified.

Evidence: `Machine API for other PracSphere products (PR-065). Callers are OAuth2 client-credentials service clients, not users, so there is no X-Tenant-ID membership to resolve. The token endpoint is public by design; every other route resolves get_service_context, which accepts only type=service tokens of an active client and takes the tenant from the token, checks its scope with require_scope, and never takes a tenant from the request.`

### INFO - OWNER_SCOPED

Path: `backend/app/api/v1/notifications.py`

Self-service module; owner-scope control verified.

Evidence: `The caller's own notification inbox. Reads, read/unread marks and read-all are limited to rows of the caller's user in the current tenant.`

### INFO - OWNER_SCOPED

Path: `backend/app/api/v1/preferences.py`

Self-service module; owner-scope control verified.

Evidence: `The caller's own saved screen preferences. Every route reads or writes only the caller's rows in the current tenant.`

### INFO - TENANT_IDENTITY

Path: `backend/app/api/v1/tenants.py`

Tenant-context exemption applied; replacement control verified.

Evidence: `Tenant directory used to choose a tenant before an X-Tenant-ID exists. Every route authenticates the caller, and a route that addresses a tenant by path verifies the caller's active membership.`

### LOW - PASSWORD

Path: `backend/app/services/password_reset.py`

Password-related source has no obvious password-hash marker; review manually.

### LOW - PASSWORD

Path: `backend/app/api/deps.py`

Password-related source has no obvious password-hash marker; review manually.

### LOW - PASSWORD

Path: `backend/app/models/__init__.py`

Password-related source has no obvious password-hash marker; review manually.

### LOW - PASSWORD

Path: `backend/app/models/password_reset.py`

Password-related source has no obvious password-hash marker; review manually.

### LOW - PASSWORD

Path: `backend/app/core/mail.py`

Password-related source has no obvious password-hash marker; review manually.

### LOW - PASSWORD

Path: `backend/app/core/exceptions.py`

Password-related source has no obvious password-hash marker; review manually.

### LOW - PASSWORD

Path: `backend/app/core/logging.py`

Password-related source has no obvious password-hash marker; review manually.

### LOW - PASSWORD

Path: `backend/app/services/filings/recorded.py`

Password-related source has no obvious password-hash marker; review manually.

### LOW - PASSWORD

Path: `backend/app/services/plugin/oauth.py`

Password-related source has no obvious password-hash marker; review manually.

### LOW - PASSWORD

Path: `backend/app/services/plugin/catalogue.py`

Password-related source has no obvious password-hash marker; review manually.

### LOW - PASSWORD

Path: `backend/app/services/incorporation_import/pdf_text.py`

Password-related source has no obvious password-hash marker; review manually.

### LOW - PASSWORD

Path: `backend/app/services/incorporation/importer.py`

Password-related source has no obvious password-hash marker; review manually.

### LOW - PASSWORD

Path: `backend/app/api/v1/access.py`

Password-related source has no obvious password-hash marker; review manually.

### LOW - PASSWORD

Path: `backend/app/api/v1/settings.py`

Password-related source has no obvious password-hash marker; review manually.

### LOW - PASSWORD

Path: `backend/app/vendor/pracauth_client/client.py`

Password-related source has no obvious password-hash marker; review manually.

### LOW - PASSWORD

Path: `backend/app/vendor/pracauth_client/testing.py`

Password-related source has no obvious password-hash marker; review manually.

### INFO - AUTHORIZATION

Path: `backend/app/core/rbac.py`

Privileged membership-role bypass/guard present; confirm this is intentional.

### INFO - AUTHORIZATION

Path: `backend/app/core/tenancy.py`

Privileged membership-role bypass/guard present; confirm this is intentional.

### INFO - AUTHORIZATION

Path: `backend/app/core/permissions.py`

Privileged membership-role bypass/guard present; confirm this is intentional.

### INFO - AUTHORIZATION

Path: `backend/app/services/plugin/actions.py`

Privileged membership-role bypass/guard present; confirm this is intentional.

### INFO - AUTHORIZATION

Path: `backend/app/services/plugin/oauth.py`

Privileged membership-role bypass/guard present; confirm this is intentional.

### INFO - AUTHORIZATION

Path: `backend/app/api/v1/incorporations.py`

Privileged membership-role bypass/guard present; confirm this is intentional.

### INFO - AUTHORIZATION

Path: `backend/app/api/v1/access.py`

Privileged membership-role bypass/guard present; confirm this is intentional.

### INFO - AUTHORIZATION

Path: `backend/app/api/v1/rbac.py`

Privileged membership-role bypass/guard present; confirm this is intentional.

### INFO - AUTHORIZATION

Path: `backend/app/api/v1/event_filing_work_orders.py`

Privileged membership-role bypass/guard present; confirm this is intentional.

### INFO - AUTHORIZATION

Path: `backend/app/api/v1/settings.py`

Privileged membership-role bypass/guard present; confirm this is intentional.

### INFO - AUTHORIZATION

Path: `backend/app/api/v1/integration_clients.py`

Privileged membership-role bypass/guard present; confirm this is intentional.

### INFO - AUTHORIZATION

Path: `backend/app/api/v1/intelligence.py`

Privileged membership-role bypass/guard present; confirm this is intentional.

### INFO - AUTHORIZATION

Path: `backend/app/api/v1/observability.py`

Privileged membership-role bypass/guard present; confirm this is intentional.

### INFO - AUTHORIZATION

Path: `backend/app/api/v1/security.py`

Privileged membership-role bypass/guard present; confirm this is intentional.

## Interpretation

HIGH/CRITICAL findings require remediation before release. INFO findings are intentional-review items rather than automatic defects.
