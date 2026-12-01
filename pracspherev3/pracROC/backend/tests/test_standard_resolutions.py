import uuid
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.api.v1.document_templates import install_standard_resolutions, list_standard_resolutions
from app.core.tenancy import TenantContext
from app.models.document_template import DocumentTemplate
from app.models.document_template_version import DocumentTemplateVersion
from app.services.documents.merge_fields import MERGE_FIELD_KEYS, extract_variables, render_body
from app.services.documents.standard_resolutions import STANDARD_DOCUMENTS, STANDARD_RESOLUTIONS

SHIPPED_FORMS = {"ADT-1", "AOC-4", "CHG-1", "DIR-12", "INC-22", "PAS-3", "MGT-14", "INC-24"}
TOTAL = len(STANDARD_RESOLUTIONS) + len(STANDARD_DOCUMENTS)


class FakeResult:
    def __init__(self, rows):
        self._rows = rows

    def scalars(self):
        return self

    def all(self):
        return list(self._rows)


class FakeSession:
    def __init__(self, results):
        self._results = list(results)
        self.added = []
        self.commits = 0

    def execute(self, statement):
        return FakeResult(self._results.pop(0))

    def add(self, row):
        if getattr(row, "id", None) is None:
            row.id = uuid.uuid4()
        self.added.append(row)

    def flush(self):
        pass

    def commit(self):
        self.commits += 1


def make_context(role="owner"):
    return TenantContext(
        tenant=SimpleNamespace(id=uuid.uuid4()),
        membership_role=role,
        user=SimpleNamespace(id=uuid.uuid4()),
    )


def test_every_placeholder_is_a_catalogue_field():
    for item in STANDARD_RESOLUTIONS:
        assert not [key for key in extract_variables(item.template_body) if key not in MERGE_FIELD_KEYS], item.code


def test_inputs_cover_the_fields_the_operative_text_needs():
    # Company facts and the date come from the system; everything else the drafter must supply.
    from_system = {"company_name", "cin", "registered_office", "authorised_capital", "current_date"}
    for item in STANDARD_RESOLUTIONS:
        needed = set(extract_variables(item.body)) - from_system
        assert needed <= set(item.inputs), item.code


def test_documents_use_only_catalogue_fields_and_valid_categories():
    for item in STANDARD_DOCUMENTS:
        assert item.category in {"NOTICES", "RESOLUTIONS"}, item.code
        assert not [key for key in extract_variables(item.body) if key not in MERGE_FIELD_KEYS], item.code


def test_documents_merge_cleanly_once_inputs_are_given():
    for item in STANDARD_DOCUMENTS:
        text, missing = render_body(item.body, {key: "X" for key in MERGE_FIELD_KEYS})
        assert not missing and "{{" not in text, item.code


def test_filing_triggers_are_consistent():
    codes = [item.code for item in STANDARD_RESOLUTIONS]
    assert len(codes) == len(set(codes))
    for item in STANDARD_RESOLUTIONS:
        assert item.filing_required == (item.form_code is not None), item.code
        if item.form_code:
            assert item.form_code in SHIPPED_FORMS, item.code


def test_merged_text_leaves_no_placeholder_once_inputs_are_given():
    for item in STANDARD_RESOLUTIONS:
        values = {key: "X" for key in MERGE_FIELD_KEYS}
        text, missing = render_body(item.body, values)
        assert not missing and "{{" not in text, item.code


def test_listing_returns_labelled_inputs():
    rows = list_standard_resolutions(context=make_context())
    assert len(rows) == len(STANDARD_RESOLUTIONS)
    director = next(row for row in rows if row.code == "appointment-additional-director")
    assert [item.label for item in director.inputs] == ["Director Name", "Director DIN", "Effective Date"]
    assert director.form_code == "DIR-12"


def test_install_publishes_each_resolution_once():
    context = make_context()
    db = FakeSession([[], []])
    result = install_standard_resolutions(db=db, context=context)

    assert result.installed == TOTAL and result.skipped == 0
    templates = [row for row in db.added if isinstance(row, DocumentTemplate)]
    versions = [row for row in db.added if isinstance(row, DocumentTemplateVersion)]
    assert len(templates) == len(versions) == TOTAL
    assert {row.status for row in templates} == {"PUBLISHED"}
    assert [row.template_code for row in templates][:2] == ["RES-001", "RES-002"]
    assert db.commits == 1


def test_install_skips_titles_already_in_the_library():
    context = make_context()
    first = STANDARD_RESOLUTIONS[0]
    db = FakeSession([[f"Board Resolution - {first.title}"], ["RES-001"]])
    result = install_standard_resolutions(db=db, context=context)

    assert result.installed == TOTAL - 1
    assert result.skipped == 1
    assert [row.template_code for row in db.added if isinstance(row, DocumentTemplate)][0] == "RES-002"


def test_install_needs_an_admin():
    with pytest.raises(HTTPException) as caught:
        install_standard_resolutions(db=FakeSession([]), context=make_context(role="member"))
    assert caught.value.status_code == 403
