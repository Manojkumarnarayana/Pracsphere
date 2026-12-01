from uuid import uuid4

from app.models.director_kmp_person import DirectorKmpPerson
from app.models.director_kmp_appointment import DirectorKmpAppointment
from app.models.director_kmp_compliance_status import DirectorKmpComplianceStatus
from app.models.director_kmp_disclosure import DirectorKmpDisclosure
from app.models.other_directorship import OtherDirectorship


def test_person_is_tenant_scoped():
    tenant_id = uuid4()
    row = DirectorKmpPerson(tenant_id=tenant_id, name="Example Director")
    assert row.tenant_id == tenant_id


def test_appointment_links_to_entity():
    entity_id = uuid4()
    row = DirectorKmpAppointment(tenant_id=uuid4(), person_id=uuid4(), entity_id=entity_id, designation="Director")
    assert row.entity_id == entity_id


def test_compliance_links_to_person():
    person_id = uuid4()
    row = DirectorKmpComplianceStatus(tenant_id=uuid4(), person_id=person_id)
    assert row.person_id == person_id


def test_disclosure_links_to_person():
    person_id = uuid4()
    row = DirectorKmpDisclosure(tenant_id=uuid4(), person_id=person_id, disclosure_type="MBP-1")
    assert row.person_id == person_id


def test_other_directorship_links_to_person():
    person_id = uuid4()
    row = OtherDirectorship(tenant_id=uuid4(), person_id=person_id, company_name="Example Private Limited")
    assert row.person_id == person_id
