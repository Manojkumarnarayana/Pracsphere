from uuid import uuid4

from app.models.integration_connection import IntegrationConnection
from app.models.integration_history import IntegrationHistory
from app.models.integration_run import IntegrationRun


def test_integration_connection_is_tenant_scoped():
    tenant_id = uuid4()

    row = IntegrationConnection(
        tenant_id=tenant_id,
        integration_code="MCA_API",
        integration_name="MCA API",
        integration_type="API",
        provider_name="MCA",
    )

    assert row.tenant_id == tenant_id


def test_integration_run_links_connection():
    integration_id = uuid4()

    row = IntegrationRun(
        tenant_id=uuid4(),
        integration_id=integration_id,
    )

    assert row.integration_id == integration_id


def test_integration_history_links_connection():
    integration_id = uuid4()

    row = IntegrationHistory(
        tenant_id=uuid4(),
        integration_id=integration_id,
        event_type="INTEGRATION_CREATED",
    )

    assert row.integration_id == integration_id
