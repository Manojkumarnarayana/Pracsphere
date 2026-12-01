from decimal import Decimal
from uuid import uuid4

from app.models.ai_compliance_history import AiComplianceHistory
from app.models.ai_compliance_message import AiComplianceMessage
from app.models.ai_compliance_session import AiComplianceSession


def test_ai_compliance_session_is_tenant_scoped():
    tenant_id = uuid4()

    row = AiComplianceSession(
        tenant_id=tenant_id,
        title="Annual Filing Query",
    )

    assert row.tenant_id == tenant_id


def test_ai_compliance_message_links_session():
    session_id = uuid4()

    row = AiComplianceMessage(
        tenant_id=uuid4(),
        session_id=session_id,
        role="ASSISTANT",
        message_text="Draft response",
        confidence_score=Decimal("0.85"),
    )

    assert row.session_id == session_id


def test_ai_compliance_history_links_session():
    session_id = uuid4()

    row = AiComplianceHistory(
        tenant_id=uuid4(),
        session_id=session_id,
        event_type="SESSION_CREATED",
    )

    assert row.session_id == session_id
