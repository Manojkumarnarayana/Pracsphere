from __future__ import annotations

def evaluate_task_sequence(*, tasks: list[dict]) -> dict:
    completed: set[str] = set()
    ordered: list[str] = []
    pending = [dict(item) for item in tasks]
    while pending:
        progressed = False
        for task in list(pending):
            dependencies = {str(value) for value in task.get("depends_on", [])}
            if dependencies.issubset(completed):
                key = str(task.get("key"))
                ordered.append(key)
                completed.add(key)
                pending.remove(task)
                progressed = True
        if not progressed:
            break
    blocked = [str(item.get("key")) for item in pending]
    return {
        "ordered_task_keys": ordered,
        "blocked_task_keys": blocked,
        "sequence_valid": len(blocked) == 0,
        "automatic_task_reordering": False,
    }
