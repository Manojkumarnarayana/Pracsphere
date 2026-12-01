from app.integrations.engine.models import (
    ConnectorInstance,
    IntegrationAuditEvent,
    IntegrationEntityMapping,
    IntegrationErrorLog,
    IntegrationFieldMapping,
    IntegrationJob,
    IntegrationJobRun,
    IntegrationProvider,
)
from app.integrations.engine.service import (
    json_dump,
    json_load,
    normalize_code,
    normalize_connection_status,
    normalize_direction,
)


def test_integration_tables():

    assert (
        IntegrationProvider.__tablename__
        == "integration_providers"
    )

    assert (
        ConnectorInstance.__tablename__
        == "connector_instances"
    )

    assert (
        IntegrationEntityMapping.__tablename__
        == "integration_entity_mappings"
    )

    assert (
        IntegrationFieldMapping.__tablename__
        == "integration_field_mappings"
    )

    assert (
        IntegrationJob.__tablename__
        == "integration_jobs"
    )

    assert (
        IntegrationJobRun.__tablename__
        == "integration_job_runs"
    )

    assert (
        IntegrationErrorLog.__tablename__
        == "integration_error_logs"
    )

    assert (
        IntegrationAuditEvent.__tablename__
        == "integration_audit_events"
    )


def test_normalize_code():

    assert (
        normalize_code(
            " My CRM Connector "
        )
        == "my-crm-connector"
    )


def test_sync_directions():

    assert (
        normalize_direction(
            "Inbound"
        )
        == "inbound"
    )

    assert (
        normalize_direction(
            "bidirectional"
        )
        == "bidirectional"
    )


def test_connection_status():

    assert (
        normalize_connection_status(
            "Connected"
        )
        == "connected"
    )


def test_json_helpers():

    value = {
        "page_size": 100,
        "enabled": True,
    }

    dumped = json_dump(
        value
    )

    assert (
        json_load(
            dumped
        )
        == value
    )