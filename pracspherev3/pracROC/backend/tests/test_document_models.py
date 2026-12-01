from uuid import uuid4

from app.models.document import Document
from app.models.document_request import DocumentRequest
from app.models.document_version import DocumentVersion


def test_document_is_tenant_scoped():
    tenant_id = uuid4()
    row = Document(
        tenant_id=tenant_id,
        name="Board Resolution",
        category="MEETING",
    )
    assert row.tenant_id == tenant_id


def test_version_links_to_document():
    document_id = uuid4()
    row = DocumentVersion(
        tenant_id=uuid4(),
        document_id=document_id,
        version_number="2",
    )
    assert row.document_id == document_id


def test_request_is_tenant_scoped():
    tenant_id = uuid4()
    row = DocumentRequest(
        tenant_id=tenant_id,
        title="Signed Financial Statements",
    )
    assert row.tenant_id == tenant_id
