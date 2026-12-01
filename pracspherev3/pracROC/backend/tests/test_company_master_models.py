from uuid import uuid4

from app.models.company_capital_profile import CompanyCapitalProfile
from app.models.company_mca_sync_state import CompanyMcaSyncState
from app.models.company_office_history import CompanyOfficeHistory
from app.models.company_profile import CompanyProfile


def test_company_profile_links_to_entity():
    entity_id = uuid4()
    row = CompanyProfile(
        tenant_id=uuid4(),
        entity_id=entity_id,
    )
    assert row.entity_id == entity_id


def test_company_capital_profile_links_to_entity():
    entity_id = uuid4()
    row = CompanyCapitalProfile(
        tenant_id=uuid4(),
        entity_id=entity_id,
    )
    assert row.entity_id == entity_id


def test_mca_sync_state_links_to_entity():
    entity_id = uuid4()
    row = CompanyMcaSyncState(
        tenant_id=uuid4(),
        entity_id=entity_id,
    )
    assert row.entity_id == entity_id


def test_office_history_links_to_entity():
    entity_id = uuid4()
    row = CompanyOfficeHistory(
        tenant_id=uuid4(),
        entity_id=entity_id,
        line1="Example Office",
        city="Hyderabad",
        state="Telangana",
        postal_code="500001",
    )
    assert row.entity_id == entity_id
