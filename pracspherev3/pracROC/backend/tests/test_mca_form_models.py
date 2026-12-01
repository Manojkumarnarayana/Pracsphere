from uuid import uuid4
from app.models.mca_form_definition import McaFormDefinition
from app.models.mca_form_version import McaFormVersion
from app.models.mca_form_field import McaFormField
from app.models.mca_form_instance import McaFormInstance


def test_form_definition_tenant_scope():
    tenant_id = uuid4()
    row = McaFormDefinition(
        tenant_id=tenant_id,
        form_code="AOC-4",
        form_name="AOC-4",
        module="ANNUAL_FILING",
        filing_type="ANNUAL",
    )
    assert row.tenant_id == tenant_id


def test_form_version_links_definition():
    form_id = uuid4()
    row = McaFormVersion(
        tenant_id=uuid4(),
        form_definition_id=form_id,
        version_code="2026.1",
    )
    assert row.form_definition_id == form_id


def test_form_field_links_version():
    version_id = uuid4()
    row = McaFormField(
        tenant_id=uuid4(),
        form_version_id=version_id,
        field_key="cin",
        label="CIN",
        field_type="TEXT",
    )
    assert row.form_version_id == version_id


def test_form_instance_links_entity():
    entity_id = uuid4()
    row = McaFormInstance(
        tenant_id=uuid4(),
        form_version_id=uuid4(),
        entity_id=entity_id,
    )
    assert row.entity_id == entity_id
