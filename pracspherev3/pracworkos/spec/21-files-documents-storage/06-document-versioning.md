# Document Versioning

## Version Number

Recommended:

```text
1, 2, 3, ...
```

or a monotonic internal version field.

## Rules

- File Versions are immutable after Ready,
- new binary content creates new version,
- current version can move forward,
- previous versions remain accessible according to permissions/retention,
- version notes may be stored.

## Version Metadata

Potential:

- version_number
- change_summary
- uploaded_by
- uploaded_at
- source
- superseded flag

## Restore Previous Version

Restoring an older version should create a new current version reference or explicit restore event, not rewrite history.

## Acceptance Criteria

- immutable version history exists,
- current version is explicit,
- restore preserves lineage,
- version access is permission-checked.
