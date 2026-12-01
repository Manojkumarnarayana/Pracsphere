# Compliance rule extensions

Effective-dated MCA relaxations and notified extensions live here as `*.extensions.json`:

```json
{ "file_version": 1, "extensions": [
  { "rule_code": "CO_AOC4", "applies_if_trigger_between": ["2020-02-01", "2020-12-31"],
    "extended_due_date": "2021-03-31", "reason": "...", "source": "MCA circular no. and date" } ] }
```

The evaluator returns the original statutory date, the extended date, the reason and the source. No extension
has been authored yet: each needs a verified circular reference before it is added.
