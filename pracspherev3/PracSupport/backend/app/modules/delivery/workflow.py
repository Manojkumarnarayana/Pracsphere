"""Work-item workflow: statuses are a checklist, not a pipeline.

HARD RULE 3 (repo-root CLAUDE.md): any status can be set from any status,
including reopening ``done`` and ``cancelled`` work. Ordering such as
"usually todo -> in_progress -> in_review -> in_qa -> done" is guidance
only and is never enforced. The status vocabulary itself is validated by
the ``WorkItemStatus`` literal in ``schema.py``.

There are no evidence checks on work-item status today: no status needs
an uploaded file, a generated document or a reviewer to be recorded.
"""


# Display order only. Never enforced.
WORK_ITEM_STATUS_ORDER: tuple[str, ...] = (
    "backlog",
    "todo",
    "in_progress",
    "in_review",
    "in_qa",
    "qa_failed",
    "blocked",
    "done",
    "cancelled",
)
