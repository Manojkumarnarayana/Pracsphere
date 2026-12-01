import pytest
from pydantic import ValidationError

from app.modules.pulse.notification_risk_committee_terminal_governance_access_remediation_failure_effectiveness import (
    validate_terminal_access_disposition,
)
from app.modules.pulse.schemas import (
    ReportNotificationRiskCommitteeTerminalAccessDispositionApproval,
    ReportNotificationRiskCommitteeTerminalAccessDispositionProposal,
)


def test_permanent_revocation_terminal_disposition():
    disposition, conditions, note = validate_terminal_access_disposition(
        "access_permanently_revoked",
        None,
        "Access remains permanently revoked after ineffective terminal response.",
    )
    assert disposition == "access_permanently_revoked"
    assert conditions is None
    assert note.startswith("Access remains permanently")


def test_conditional_restoration_requires_conditions():
    disposition, conditions, _ = validate_terminal_access_disposition(
        "access_restored_with_conditions",
        "Quarterly access review; named approver; read-only scope.",
        "Controlled restoration approved subject to safeguards.",
    )
    assert disposition == "access_restored_with_conditions"
    assert "Quarterly access review" in conditions


@pytest.mark.parametrize("disposition", ["", "waived", "access_restored", "effective"])
def test_unsupported_terminal_access_disposition_is_rejected(disposition):
    with pytest.raises(ValueError, match="Unsupported terminal access disposition"):
        validate_terminal_access_disposition(disposition, None, "Evidence note")


def test_restoration_without_conditions_is_rejected():
    with pytest.raises(ValueError, match="requires explicit conditions"):
        validate_terminal_access_disposition(
            "access_restored_with_conditions",
            " ",
            "Evidence note",
        )


def test_permanent_revocation_rejects_conditions():
    with pytest.raises(ValueError, match="cannot include restoration conditions"):
        validate_terminal_access_disposition(
            "access_permanently_revoked",
            "Temporary exception",
            "Evidence note",
        )


def test_proposal_schema_enforces_restoration_conditions():
    with pytest.raises(ValidationError):
        ReportNotificationRiskCommitteeTerminalAccessDispositionProposal(
            disposition="access_restored_with_conditions",
            conditions=None,
            note="Evidence note",
        )


def test_approval_requires_meaningful_evidence():
    with pytest.raises(ValidationError):
        ReportNotificationRiskCommitteeTerminalAccessDispositionApproval(note="x")
