from datetime import UTC, datetime
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.modules.event_workflows.automation import (
    conditions_match,
)
from app.modules.event_workflows.command_integration import (
    register_workflow_command,
)
from app.modules.event_workflows.event_registry import (
    domain_event_registry,
)
from app.modules.event_workflows.schemas import (
    AutomationAction,
    AutomationCondition,
    EventEnvelope,
    ScheduleNotificationRequest,
)
from app.modules.search_discovery.command_registry import (
    command_registry,
)


def event(payload=None):
    return EventEnvelope(
        event_id=uuid4(),
        event_type="system.notification.requested",
        event_version=1,
        aggregate_type="office.task",
        aggregate_id=uuid4(),
        workspace_id=uuid4(),
        actor_user_id=uuid4(),
        occurred_at=datetime.now(UTC),
        payload=payload or {},
        metadata={},
        correlation_id=None,
        causation_id=None,
        depth=0,
    )


def test_builtin_event_types_exist() -> None:
    assert domain_event_registry.get(
        "system.notification.requested"
    ) is not None
    assert domain_event_registry.get(
        "system.reminder.due"
    ) is not None


def test_condition_evaluator_is_explicit_not_eval() -> None:
    item = event({"status": "OPEN", "labels": ["urgent"]})
    assert conditions_match(
        item,
        [{"path": "payload.status", "op": "eq", "value": "OPEN"}],
    )
    assert conditions_match(
        item,
        [{"path": "payload.labels", "op": "contains", "value": "urgent"}],
    )


def test_unsupported_condition_operator_rejected() -> None:
    with pytest.raises(ValidationError):
        AutomationCondition(
            path="payload.status",
            op="python_eval",
            value="OPEN",
        )


def test_automation_action_rejects_arbitrary_script() -> None:
    with pytest.raises(ValidationError):
        AutomationAction(
            type="RUN_SHELL",
            config={"command": "whoami"},
        )


def test_action_config_is_bounded() -> None:
    with pytest.raises(ValidationError):
        AutomationAction(
            type="REQUEST_NOTIFICATION",
            config={"body": "x" * 9000},
        )


def test_scheduled_notification_requires_source_pair() -> None:
    with pytest.raises(ValidationError):
        ScheduleNotificationRequest(
            due_at=datetime.now(UTC),
            title="Reminder",
            source_record_type="office.task",
        )


def test_workflow_command_registered() -> None:
    register_workflow_command()
    command = command_registry.get("workflow.control-center")
    assert command is not None
    assert command.requires_workspace is True
