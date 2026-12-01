# Automation Loop Prevention

## Risk

Automation A may update a record that triggers Automation A again or triggers Automation B which triggers A.

## Controls

Potential:

- correlation chain tracking
- causation chain
- maximum automation depth
- event origin metadata
- per-automation self-trigger policy
- cooldown windows
- cycle detection

## Example

```text
TaskUpdated
 -> Automation updates Task
 -> TaskUpdated
```

The second event should not create an infinite loop.

## Acceptance Criteria

- automation depth is bounded,
- self-trigger rules are explicit,
- causation chain is preserved,
- cycle failures are observable.
