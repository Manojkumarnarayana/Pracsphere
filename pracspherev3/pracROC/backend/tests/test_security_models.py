from uuid import uuid4

from app.models.access_review import AccessReview
from app.models.security_audit_event import SecurityAuditEvent
from app.models.security_event import SecurityEvent
from app.models.security_history import SecurityHistory


def test_security_audit_event_is_tenant_scoped():
    tenant_id = uuid4()

    row = SecurityAuditEvent(
        tenant_id=tenant_id,
        event_category="ACCESS",
        event_type="LOGIN",
    )

    assert row.tenant_id == tenant_id


def test_security_event_is_tenant_scoped():
    tenant_id = uuid4()

    row = SecurityEvent(
        tenant_id=tenant_id,
        event_type="ACCESS_DENIED",
        summary="Access denied to restricted resource",
    )

    assert row.tenant_id == tenant_id


def test_access_review_is_tenant_scoped():
    tenant_id = uuid4()

    row = AccessReview(
        tenant_id=tenant_id,
        review_name="Quarterly User Access Review",
    )

    assert row.tenant_id == tenant_id


def test_security_history_is_tenant_scoped():
    tenant_id = uuid4()

    row = SecurityHistory(
        tenant_id=tenant_id,
        event_type="SECURITY_EVENT_CREATED",
    )

    assert row.tenant_id == tenant_id
