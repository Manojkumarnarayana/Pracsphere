# PR-061-operational-plugin — DATABASE.md

## 1. Purpose

plugin_clients: registered redirect metadata with client secret encrypted using a signing-key-derived Fernet key.
plugin_requests: hashed consent/code lookup, kind, client/grant links, JSON payload, expiry; codes consumed once.
plugin_grants: UUID, tenant/user/client, scopes, expiry/revocation, timestamps.
plugin_tokens: hashed opaque access/refresh tokens, grant, scopes, expiry/revocation.
plugin_receipts: UUID, tenant/user/grant, operation_key, action,input_hash,status,result,before,timestamps; unique (tenant_id,user_id,operation_key).

Existing business tables remain authoritative. Mutation reference checks require same tenant; active tenant_memberships validate assigned users. Writes lock referenced records. Normal handler commits flush inside the connector transaction; final commit includes receipt and audit/history.
