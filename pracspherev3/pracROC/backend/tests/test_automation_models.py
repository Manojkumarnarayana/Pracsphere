from uuid import uuid4

from app.models.automation_history import AutomationHistory
from app.models.automation_rule import AutomationRule
from app.models.automation_run import AutomationRun


def test_automation_rule_is_tenant_scoped():
    tenant_id = uuid4()

    row = AutomationRule(
        tenant_id=tenant_id,
        rule_code="DUE_DATE_REMINDER",
        rule_name="Due Date Reminder",
        trigger_type="DUE_DATE",
        action_type="CREATE_REMINDER",
    )

    assert row.tenant_id == tenant_id


def test_automation_run_links_rule():
    rule_id = uuid4()

    row = AutomationRun(
        tenant_id=uuid4(),
        rule_id=rule_id,
    )

    assert row.rule_id == rule_id


def test_automation_history_links_rule():
    rule_id = uuid4()

    row = AutomationHistory(
        tenant_id=uuid4(),
        rule_id=rule_id,
        event_type="AUTOMATION_RULE_CREATED",
    )

    assert row.rule_id == rule_id
