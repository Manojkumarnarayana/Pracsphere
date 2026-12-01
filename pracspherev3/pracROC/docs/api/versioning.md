# API Versioning

This document states how the PracROC API is versioned today (a single URL version, `/api/v1`, with no
compatibility or deprecation mechanism yet), sets out the compatibility rules and deprecation process
the team should follow from here, and explains how form-definition versions and compliance-rule versions
relate to, and are deliberately decoupled from, the API version. It also records the status of the
OpenAPI document and the generated frontend client. It is for API maintainers and integrators. Facts were
read from `backend/app/main.py`, `backend/app/core/config.py`, `backend/app/api/router.py`, the
`mca_form_*` and `compliance_rule*` models, `form-definitions/`, `frontend/src/api/` and `CHANGELOG.md`.
Nothing was executed.

## Current implementation

### URL version

- Every API route except the unprefixed `GET /health` is mounted under `settings.api_prefix`, default
  `/api/v1` (`backend/app/core/config.py`, overridable through the `API_PREFIX` environment variable
  because `Settings` is a pydantic-settings model). `backend/app/api/router.py` passes the prefix to each
  `include_router` call; the routers themselves do not know their version.
- There is no `/api/v2`, no version header, no media-type versioning and no per-route version.
- The FastAPI application declares `version="0.1.0"` (`main.py`); `backend/pyproject.toml` and
  `frontend/package.json` are also `0.1.0`. `CHANGELOG.md` has a single `## Unreleased` section; no
  release has been tagged.
- The frontend hard-codes the prefix in each client module (`'/api/v1/clients'` in
  `frontend/src/api/clients.ts`, `'/api/v1/auth/refresh'` in `client.ts`), so changing `API_PREFIX` on the
  server would break the shipped frontend.

### Compatibility mechanisms that exist

- `detail` is retained on every error body alongside the newer `error` object precisely so older
  clients keep working (`core/exceptions.py` docstring). This is the only deliberate compatibility shim
  in the codebase.
- `Read` models declare `created_at` / `updated_at` as `datetime | None = None` so tables that predate
  `TimestampMixin` still serialise.
- `IntegrationConnectionRead` masks `credential_reference`, `oauth_connection_reference` and
  `webhook_reference` as `********`; `update_integration` ignores the mask if a client echoes it back.
  This is a forward-compatible write rule rather than a version rule.

### Deprecation mechanisms

None. There is no `Deprecation` or `Sunset` header, no `deprecated=True` flag on any route decorator
(none found under `backend/app/api/v1/`), and no documented removal list.

### Schema and data versioning (distinct from API versioning)

| Versioned thing | Mechanism as built | Relationship to API version |
| --- | --- | --- |
| Database schema | Alembic, `backend/migrations/versions/` — 60 files, linear chain `0002_authentication` … `0051_release_acceptance`, then nine `0052_*` branches off `0051_release_acceptance` merged by `0053_mockscreen_merge` (a merge revision with a tuple `down_revision`). | Independent. A migration may add columns without an API change; `Read` models pick up new columns as optional fields. |
| MCA form definitions | Table `mca_form_definitions` (`form_code`, `form_name`, `module`, `filing_type`, `is_active`) with child `mca_form_versions` (`version_code`, `effective_from`, `effective_to`, `schema_json`, `applicability_json`, `is_current`). `mca_form_instances.form_version_id` is a `RESTRICT` foreign key, so a version in use cannot be deleted. `form_validation_rules` also hang off `mca_form_versions`. API: `GET/POST /mca/forms/{form_id}/versions`, `GET /mca/form-versions`, `GET /mca/form-versions/{version_id}` plus `/fields`, `/attachments`, `/signatories`. | Independent by design (platform rule 1 and 9). A new MCA form version is data, created through the existing `v1` endpoints; it must never require an API version bump. |
| Form definition files | `form-definitions/company/*/definition.json` and `form-definitions/llp/*/definition.json` (14 files) are all the empty object `{}`; the `README.md` beside each names the form. No loader reads them (`backend/scripts/import_forms.py` is a placeholder). | Not yet connected. Target: `import_forms.py` upserts a `mca_form_versions` row per file with `version_code` taken from the file. |
| Compliance rules | Table `compliance_rules` (`code`, `name`, `module`, `compliance_type`, `form_code`, `frequency`, `trigger_type`, `due_offset_days`, `due_date_basis`, `priority`, `is_active`) plus `compliance_rule_applicability` conditions. There is **no version column**; a changed rule is edited in place through `PATCH /compliance/rules/{rule_id}` and `is_active=False` is the only retirement. `compliance-rules/` in the repo root holds a README and six empty sub-folders (`annual-filing`, `company`, `directors`, `event-based`, `llp`, `share-capital`, each only `.gitkeep`); no rule files exist and nothing loads them (`backend/scripts/rebuild_compliance.py` is a placeholder). | Independent. Target (platform rule 2 and 9): `rule_version` / `effective_from` / `effective_to` on `compliance_rules` or a `compliance_rule_versions` table, with `compliance_items.rule_id` pointing at the version that generated them. |
| Documents and templates | `document_versions`, `document_template_versions`, `meeting_minutes_versions`, `ai_drafting_versions` keep immutable copies (platform rule 6). | Independent. |

### OpenAPI and generated clients

- FastAPI generates the OpenAPI document at runtime. `main.py` serves `/openapi.json`, `/docs` and
  `/redoc` only when `settings.is_local_environment` is true (`APP_ENV` in `development`, `dev`, `local`,
  `test`, `testing`); in every other environment the three URLs are disabled (`None`).
- The PR-054 audit (re-run 2026-10-03T11:31Z) inventoried 600 OpenAPI operations across 597 route
  functions and 59 schema modules (`docs/audits/pr054-api-contract-validation.md`).
- `frontend/src/api/generated/` exists and is empty. The frontend uses 55 hand-written files in
  `frontend/src/api/*.ts` (53 resource modules plus `client.ts` and `errors.ts`) whose TypeScript types mirror the Pydantic `Read` models by hand
  (`ComplianceItem` in `compliance.ts` matches `ComplianceItemRead`). `frontend/package.json` lists no
  OpenAPI generator (no `openapi-typescript`, `orval` or similar) and no script that fetches the schema.
- Consequence: a backend field rename is not caught at compile time; the PR-054 contract audit is the
  only cross-check, and it is static.

## Target design (not yet implemented)

### Version identity

- Keep URL versioning. `v1` remains the only version until a breaking change is unavoidable; additive
  change stays inside `v1`.
- Expose the build identity on `GET /api/v1/health` (`version`, git SHA) so clients can report what they
  talked to; today the body is `{"status": "ok", "service": "pracroc-backend"}`.
- Move the frontend prefix into one constant (`API_PREFIX` beside `baseURL` in `client.ts`) so a server
  prefix change is one edit.

### Compatibility rules for `v1`

Allowed without a version bump (clients must tolerate):

1. New optional request fields with defaults; new response fields; new query parameters; new routes;
   new enum values in free-text status columns (clients must not fail on unknown values).
2. Relaxing validation (longer `max_length`, accepting a new format).
3. Adding `error.code` values (clients fall back on the HTTP status).

Breaking, and therefore requires either a new route under `v1` with a different name or a `v2`:

1. Removing or renaming a field, route or query parameter; changing a field's type or nullability.
2. Changing a status code for an existing outcome, or changing the list shape from bare array to
   envelope (the pagination migration in [pagination.md](pagination.md) must therefore run route by route
   with the frontend, or use a new query parameter / media type during transition).
3. Tightening validation so previously valid requests fail.
4. Changing the meaning of a `status` value or the state machine behind an action route.

### Deprecation process

1. Mark the route `deprecated=True` in the decorator so OpenAPI shows it, add `Deprecation: true` and
   `Sunset: <RFC 1123 date>` response headers from a small middleware or dependency, and log a counter
   per deprecated route (observability, PR-049).
2. Record the deprecation in `CHANGELOG.md` under `### Deprecated` with the replacement route and the
   sunset date; minimum notice one minor release or 90 days, whichever is longer, once releases are
   tagged.
3. Remove only after the sunset date and after the access logs show no traffic for 30 days.
4. Form-version and rule-version retirement follows the data path (`effective_to`, `is_active=False`),
   never an API deprecation: historic filings must keep resolving their original version.

### OpenAPI as a build artefact

1. Export the schema in CI with a short Python snippet (`from app.main import app;
   json.dump(app.openapi(), ...)`) into `docs/api/openapi.json` or a build artefact, so the contract is
   reviewable in pull requests without running a server. (Proposal; no such script exists today and
   `.github/workflows/*.yml` are manual-trigger placeholders.)
2. Generate `frontend/src/api/generated/` from that file (`openapi-typescript` for types, or `orval` for
   typed clients) and migrate the hand-written modules to import the generated types, keeping the
   hand-written functions as thin wrappers.
3. Diff the exported schema between commits in CI and fail on breaking changes against the rules above
   (`oasdiff` or equivalent).

## Gaps

1. No deprecation headers, flags or policy; no tagged release and a single `Unreleased` changelog
   section.
2. `compliance_rules` is edited in place with no version or effective-date columns, so items generated
   under an earlier rule cannot cite it (platform rules 2 and 9 not yet met).
3. `form-definitions/**/definition.json` are empty and unloaded; form versions exist only as database
   rows created through the API.
4. `frontend/src/api/generated/` is empty; types are duplicated by hand in 53 resource modules.
5. OpenAPI is runtime-only and disabled outside local environments; no exported, diffable contract.
6. The API prefix is hard-coded in every frontend client module.

## Related

- [conventions.md](conventions.md), [pagination.md](pagination.md), [errors.md](errors.md)
- [../architecture/form-engine.md](../architecture/form-engine.md),
  [../architecture/compliance-engine.md](../architecture/compliance-engine.md),
  [../database/migrations.md](../database/migrations.md)
- [../../specs/PR-017-mca-form-engine/README.md](../../specs/PR-017-mca-form-engine/README.md),
  [../../specs/PR-014-compliance-engine/README.md](../../specs/PR-014-compliance-engine/README.md),
  [../../specs/PR-054-api-contract-validation/README.md](../../specs/PR-054-api-contract-validation/README.md),
  [../../specs/PR-049-observability/README.md](../../specs/PR-049-observability/README.md)
- [../../CHANGELOG.md](../../CHANGELOG.md), [../../CLAUDE.md](../../CLAUDE.md)

_Last reviewed: 2026-10-03 (static review of the working tree)._
