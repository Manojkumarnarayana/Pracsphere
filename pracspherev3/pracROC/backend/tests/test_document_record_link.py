"""A document can be linked to (or unlinked from) the record it belongs to."""

import uuid
from types import SimpleNamespace

from app.api.v1 import documents as documents_api
from app.core.tenancy import TenantContext
from app.schemas.documents import DocumentUpdate


class FakeSession:
    def __init__(self):
        self.commits = 0

    def commit(self):
        self.commits += 1

    def refresh(self, row):
        pass


def context():
    return TenantContext(
        tenant=SimpleNamespace(id=uuid.uuid4()),
        membership_role="owner",
        user=SimpleNamespace(id=uuid.uuid4(), full_name="Asha", email="asha@example.com"),
    )


def run_update(monkeypatch, row, payload):
    monkeypatch.setattr(documents_api, "get_document_or_404", lambda db, tenant_id, document_id: row)
    monkeypatch.setattr(documents_api, "attach_display_fields", lambda db, tenant_id, rows: rows)
    return documents_api.update_document(row.id, payload, FakeSession(), context())


def test_links_a_document_to_a_record(monkeypatch):
    row = SimpleNamespace(id=uuid.uuid4(), related_reference_type=None, related_reference_id=None)
    result = run_update(monkeypatch, row, DocumentUpdate(related_reference_type="fixed_asset", related_reference_id="abc-123"))
    assert result.related_reference_type == "FIXED_ASSET"
    assert result.related_reference_id == "abc-123"


def test_clearing_the_type_clears_the_link(monkeypatch):
    row = SimpleNamespace(id=uuid.uuid4(), related_reference_type="FIXED_ASSET", related_reference_id="abc-123")
    result = run_update(monkeypatch, row, DocumentUpdate(related_reference_type=None))
    assert result.related_reference_type is None
    assert result.related_reference_id is None
