from uuid import uuid4

from app.models.filing_record import FilingRecord
from app.models.filing_status_history import FilingStatusHistory


def test_filing_record_is_tenant_scoped():
    tenant_id = uuid4()

    row = FilingRecord(
        tenant_id=tenant_id,
        entity_id=uuid4(),
        filing_category="ANNUAL",
        form_code="AOC-4",
    )

    assert row.tenant_id == tenant_id


def test_filing_record_links_entity():
    entity_id = uuid4()

    row = FilingRecord(
        tenant_id=uuid4(),
        entity_id=entity_id,
        filing_category="EVENT",
        form_code="DIR-12",
    )

    assert row.entity_id == entity_id


def test_filing_history_links_filing():
    filing_id = uuid4()

    row = FilingStatusHistory(
        tenant_id=uuid4(),
        filing_id=filing_id,
        event_type="STATUS_CHANGED",
    )

    assert row.filing_id == filing_id
