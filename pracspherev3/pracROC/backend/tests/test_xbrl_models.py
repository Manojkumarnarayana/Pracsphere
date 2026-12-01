from uuid import uuid4

from app.models.xbrl_fact_mapping import XbrlFactMapping
from app.models.xbrl_history import XbrlHistory
from app.models.xbrl_workspace import XbrlWorkspace


def test_xbrl_workspace_is_tenant_scoped():
    tenant_id = uuid4()

    row = XbrlWorkspace(
        tenant_id=tenant_id,
        entity_id=uuid4(),
        financial_year_id=uuid4(),
    )

    assert row.tenant_id == tenant_id


def test_xbrl_fact_links_workspace():
    workspace_id = uuid4()

    row = XbrlFactMapping(
        tenant_id=uuid4(),
        workspace_id=workspace_id,
        source_label="Revenue",
    )

    assert row.workspace_id == workspace_id


def test_xbrl_history_links_workspace():
    workspace_id = uuid4()

    row = XbrlHistory(
        tenant_id=uuid4(),
        workspace_id=workspace_id,
        event_type="STATUS_CHANGED",
    )

    assert row.workspace_id == workspace_id
