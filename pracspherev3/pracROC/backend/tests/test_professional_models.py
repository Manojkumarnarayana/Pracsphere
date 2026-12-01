from uuid import uuid4

from app.models.professional import Professional
from app.models.professional_certification import ProfessionalCertification
from app.models.professional_entity_appointment import ProfessionalEntityAppointment


def test_professional_is_tenant_scoped():
    tenant_id = uuid4()
    row = Professional(
        tenant_id=tenant_id,
        professional_type="CA",
        name="Example Auditor",
    )
    assert row.tenant_id == tenant_id


def test_appointment_links_professional_and_entity():
    professional_id = uuid4()
    entity_id = uuid4()

    row = ProfessionalEntityAppointment(
        tenant_id=uuid4(),
        professional_id=professional_id,
        entity_id=entity_id,
        appointment_type="STATUTORY_AUDITOR",
    )

    assert row.professional_id == professional_id
    assert row.entity_id == entity_id


def test_certification_links_professional():
    professional_id = uuid4()

    row = ProfessionalCertification(
        tenant_id=uuid4(),
        professional_id=professional_id,
        certification_code="AOC4",
    )

    assert row.professional_id == professional_id
