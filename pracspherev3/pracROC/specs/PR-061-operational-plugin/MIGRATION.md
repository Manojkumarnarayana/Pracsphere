# PR-061-operational-plugin — MIGRATION.md

## 1. Purpose

Revision0060_operational_plugin follows0059_invitation_workspace_merge. Creates five plugin tables, lookup/expiry indexes and six permission codes. Upgrade does not alter statutory records. Downgrade removes plugin tables and only the new permission links/codes. It destroys connector grants and receipt history; export required receipts before rollback. Rolling back source without schema downgrade preserves history. Test migrations only on an isolated database before deployment; back up the live database before applying.
