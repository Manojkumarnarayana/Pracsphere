from pathlib import Path


def test_security_api_filters_tenant():
    text = Path("app/api/v1/security.py").read_text(encoding="utf-8")

    assert "SecurityAuditEvent.tenant_id == context.tenant.id" in text
    assert "SecurityEvent.tenant_id == context.tenant.id" in text
    assert "AccessReview.tenant_id == context.tenant.id" in text
    assert "SecurityHistory.tenant_id == context.tenant.id" in text


def test_security_event_update_is_tenant_scoped():
    text = Path("app/api/v1/security.py").read_text(encoding="utf-8")

    assert "SecurityEvent.id == event_id" in text
    assert "SecurityEvent.tenant_id == context.tenant.id" in text
