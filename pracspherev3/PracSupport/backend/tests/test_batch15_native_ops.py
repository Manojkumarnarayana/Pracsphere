from datetime import UTC, datetime

from app.modules.collectors.schema import (
    LogSourceCreate,
    PrometheusTargetCreate,
)
from app.modules.collectors.service import parse_prometheus_text
from app.modules.notifications.schema import NotificationPolicyCreate
from app.modules.oncall.schema import (
    EscalationPolicyCreate,
    OnCallRotationCreate,
    OnCallScheduleCreate,
)
from app.modules.runbooks.schema import (
    RemediationExecutionCreate,
    RemediationPolicyCreate,
    RunbookCreate,
    RunbookStep,
)
from app.modules.status_page.schema import StatusComponentCreate


def test_prometheus_parser():
    text = """
# HELP demo_metric Demo
demo_metric{method="GET",code="200"} 12.5
another_metric 7
"""
    samples = parse_prometheus_text(text)

    assert len(samples) == 2
    assert samples[0]["metric_name"] == "demo_metric"
    assert samples[0]["labels"]["method"] == "GET"
    assert samples[0]["value"] == 12.5


def test_prometheus_target_schema():
    target = PrometheusTargetCreate(
        key="LOCAL-METRICS",
        name="Local metrics",
        url="http://localhost:9000/metrics",
    )

    assert target.interval_seconds == 30


def test_log_source_schema():
    source = LogSourceCreate(
        key="APP-LOG",
        name="Application log",
        path=r"D:\logs\app.log",
    )

    assert source.start_at_end is True


def test_oncall_schema():
    schedule = OnCallScheduleCreate(
        key="PRIMARY",
        name="Primary",
    )

    rotation = OnCallRotationCreate(
        schedule_key="PRIMARY",
        name="Daily",
        user_ids=["user-1"],
        starts_at=datetime.now(UTC),
    )

    assert schedule.timezone == "Asia/Kolkata"
    assert rotation.shift_hours == 24


def test_escalation_schema():
    policy = EscalationPolicyCreate(
        key="P1-ESCALATION",
        name="P1 Escalation",
        severities=["critical"],
        levels=[
            {
                "delay_minutes": 0,
                "target_type": "oncall_schedule",
                "target_key": "PRIMARY",
            }
        ],
    )

    assert len(policy.levels) == 1


def test_notification_policy_schema():
    policy = NotificationPolicyCreate(
        key="ALERT-PRIMARY",
        name="Alert primary",
        event_types=["alert.triggered"],
        target_key="PRIMARY",
    )

    assert policy.channel == "internal"


def test_status_component_schema():
    component = StatusComponentCreate(
        key="PRACSUPPORT",
        name="PracSupport",
        service_ci_key="SVC-PRACSUPPORT",
    )

    assert component.public is True


def test_runbook_schema():
    runbook = RunbookCreate(
        key="SAFE-CHECK",
        name="Safe Check",
        steps=[
            RunbookStep(
                name="Check",
                command="echo ok",
            )
        ],
    )

    assert runbook.approval_required is True


def test_remediation_policy_schema():
    policy = RemediationPolicyCreate(
        key="CPU-REMEDIATION",
        name="CPU Remediation",
        runbook_key="SAFE-CHECK",
    )

    assert policy.auto_propose is True
    assert policy.approval_required is True


def test_execution_schema():
    execution = RemediationExecutionCreate(
        runbook_key="SAFE-CHECK",
        source_type="alert",
        source_id="alert-1",
    )

    assert execution.source_type == "alert"