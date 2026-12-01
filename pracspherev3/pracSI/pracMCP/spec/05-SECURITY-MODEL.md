# 05 Security model

## OFC-01..06: private-office boundary (8 November 2026)

Fixed chat/client-helper paths relay permitted originals through an admin-approved local PS connection, using its owner's real server-held JWT. Canonical person/status/grants, live session, exact tenant, original key/session, connection status/expiry/apps/class and enabled AI ceiling are checked before/after work. Direct JWTs cannot assert local trust. PracAI/Vault own client ACLs, model choices and regulated-field policy.

All generic MCP bearer forwarding requires deployment-owned exact app-key/URL approval, independently of console rows. Wrong app bindings, unapproved targets, environment proxies and redirects cannot redirect tokens. Local PS tool output receives fresh final identity/policy checks; owning apps still enforce client assignments/actions. All initial MCP requests and console authority use canonical identity, preventing stale-admin PS approvals. Cross-tenant connection management/mapping is refused.

Private transport is bounded/rate-limited/no-store. Logs/audit/errors omit prose, raw dynamic argument names and arbitrary labels; outbound audit headers use opaque connection UUIDs. Stored person sessions remain encrypted. SQL binds are hidden; application access/error diagnostics exclude URI/driver detail, and outbox failures are fixed outcomes. This is source verification, not deployment or universal legacy business-app client-ACL verification.

1. **One identity: a real person.** Every upstream call carries that person's PracAuth access token. pracMCP never
   holds an app service key and never sends "on behalf of" headers an app would have to trust. Each app keeps
   checking its own grant (`app:<key>:<level>`) and its own RBAC.
2. **Agent sessions are the person's, separate and revocable.** A connection's sign-in creates its own PracAuth
   session (not the browser's). Ending it in PracAuth, removing the person's `app:pracmcp` grant, revoking the
   connection or reaching `expires_at` stops the agent on its next call.
3. **Keys and tokens at rest.** `pmcp_` keys: only SHA-256 stored. PracAuth refresh/access tokens: Fernet
   (`ENCRYPTION_KEYS`, MultiFernet, `python -m app.crypto rotate`). Losing the keys loses no business data;
   connections must be signed in again.
4. **Data class gate (SUITE-CONTRACTS s3).** The agent's model may be an external provider, so the ceiling defaults
   to internal; personal_sensitive is possible only for a connection marked local-model and set by a PracMCP admin.
   A tool that does not declare a data class is treated as personal_sensitive. The app's own ceiling caps everyone.
5. **No destructive tools, no human steps** through the gateway (v1). Writes need two switches (connection, app).
6. **Logs without content.** Argument names and a digest only; results are not stored.
7. **Prompt injection.** Tool results come from client data and may contain instructions. pracMCP passes them
   unchanged; agents must treat tool output as data. The data-class gate and the no-destructive rule limit what an
   injected instruction could do.

Threats considered: stolen agent key (revoke or rotate; key alone is useless once the connection is revoked; rate
limit), stolen database (tokens encrypted, keys hashed), a compromised upstream app (it receives the person's token,
which in v1 is also valid at the other apps: Q-02), an agent asking for more than allowed (refused and logged).
