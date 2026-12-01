import copy
import json
import re
import uuid
from types import SimpleNamespace

import pytest

from app.forms.loader import (
    DEFINITIONS_ROOT,
    DefinitionError,
    import_definitions,
    load_documents,
    validate_document,
)
from app.models.mca_form_attachment_rule import McaFormAttachmentRule
from app.models.mca_form_definition import McaFormDefinition
from app.models.mca_form_field import McaFormField
from app.models.mca_form_signatory_rule import McaFormSignatoryRule
from app.models.mca_form_version import McaFormVersion

SEEDED = {
    "RUN", "DIR-3", "DIR-12", "INC-22", "INC-24", "INC-33", "MGT-14",
    "INC-32", "INC-9", "INC-20A", "INC-34", "INC-35", "ADT-1",
}
PRE_INCORPORATION = {"INC-32", "INC-9", "INC-34", "INC-35"}


class FakeResult:
    def __init__(self, rows):
        self.rows = rows

    def scalars(self):
        return self

    def first(self):
        return self.rows[0] if self.rows else None

    def all(self):
        return self.rows


class FakeSession:
    def __init__(self, results=()):
        self._results = list(results)
        self.statements = []
        self.added = []

    def execute(self, statement):
        self.statements.append(statement)
        return FakeResult(self._results.pop(0) if self._results else [])

    def add(self, row):
        self.added.append(row)

    def flush(self):
        pass


def added(db, model):
    return [row for row in db.added if isinstance(row, model)]


def test_repository_definitions_include_the_seeded_forms_and_are_valid():
    documents = load_documents()
    codes = {doc["definition"]["form_code"] for doc in documents}

    assert SEEDED <= codes
    for doc in documents:
        version = doc["versions"][0]
        provenance = version["schema_json"]["provenance"]
        # AI-drafted statutory content stays flagged until a professional reviews it.
        assert provenance["review_status"] == "PENDING_PROFESSIONAL_REVIEW"
        assert provenance["reviewed_by"] is None
        words = {word for field in version["fields"] for word in re.split(r"[._]", field["field_key"])}
        # Identity numbers and secrets are never part of a seeded definition.
        assert not words & {"pan", "aadhaar", "password", "gstin", "tan"}


def test_pre_incorporation_forms_do_not_require_a_cin():
    documents = {doc["definition"]["form_code"]: doc for doc in load_documents(form_codes=PRE_INCORPORATION)}

    assert set(documents) == PRE_INCORPORATION
    for code, doc in documents.items():
        fields = {field["field_key"]: field for field in doc["versions"][0]["fields"]}
        # No CIN exists before incorporation; the company is identified by its proposed name.
        assert not fields.get("company.cin", {}).get("required"), code
        assert fields["company.proposed_name"]["required"], code


def test_import_creates_definition_version_fields_and_rules_for_the_tenant():
    tenant_id = uuid.uuid4()
    doc = next(doc for doc in load_documents(form_codes={"DIR-12"}))
    db = FakeSession([[], []])

    result = import_definitions(db, tenant_id, [doc])

    assert result.forms_created == ["DIR-12"]
    assert result.versions_created == ["DIR-12 2026.1", "DIR-12 2026.2"]
    (definition,) = added(db, McaFormDefinition)
    old_version, version = added(db, McaFormVersion)
    assert not old_version.is_current
    fields = [row for row in added(db, McaFormField) if row.form_version_id == version.id]
    assert definition.form_code == "DIR-12" and definition.tenant_id == tenant_id
    assert version.form_definition_id == definition.id and version.is_current and version.version_code == "2026.2"
    # 2026.2 binds the director's name to the real column (2026.1 named a non-existent full_name column).
    assert "director_kmp_people.full_name" not in {f.binding_path for f in fields}
    assert "director_kmp_people.name" in {f.binding_path for f in fields}
    assert json.loads(version.schema_json)["provenance"]["review_status"] == "PENDING_PROFESSIONAL_REVIEW"
    assert [field.field_key for field in fields][0] == "company.cin"
    assert {row.tenant_id for row in db.added} == {tenant_id}
    assert {row.form_version_id for row in fields + added(db, McaFormAttachmentRule) + added(db, McaFormSignatoryRule)} <= {old_version.id, version.id}
    assert json.loads(next(f for f in fields if f.field_key == "change.type").validation_json)["options"][0] == "APPOINTMENT"


def test_reimport_leaves_an_existing_version_untouched():
    tenant_id = uuid.uuid4()
    doc = load_documents(form_codes={"MGT-14"})[0]
    existing = SimpleNamespace(id=uuid.uuid4(), **{key: doc["definition"][key] for key in ("form_name", "module", "filing_type", "description", "is_active")})
    version = SimpleNamespace(version_code="2026.1", is_current=True)
    db = FakeSession([[existing], [version]])

    result = import_definitions(db, tenant_id, [doc])

    assert db.added == []
    assert result.versions_skipped == ["MGT-14 2026.1"]
    assert result.forms_created == result.forms_updated == []
    assert version.is_current


def test_a_new_current_version_retires_the_previous_one():
    doc = copy.deepcopy(load_documents(form_codes={"RUN"})[0])
    doc["versions"][0]["version_code"] = "2027.1"
    existing = SimpleNamespace(id=uuid.uuid4(), **{key: doc["definition"][key] for key in ("form_name", "module", "filing_type", "description", "is_active")})
    old = SimpleNamespace(version_code="2026.1", is_current=True)
    db = FakeSession([[existing], [old]])

    result = import_definitions(db, uuid.uuid4(), [doc])

    assert result.versions_created == ["RUN 2027.1"]
    assert old.is_current is False


@pytest.mark.parametrize(
    "mutate",
    [
        lambda doc: doc.update(format_version=2),
        lambda doc: doc["definition"].pop("form_code"),
        lambda doc: doc.update(versions=[]),
        lambda doc: doc["versions"].append(copy.deepcopy(doc["versions"][0])),
        lambda doc: doc["versions"][0]["fields"].append(copy.deepcopy(doc["versions"][0]["fields"][0])),
        lambda doc: doc["versions"][0].update(effective_from="18/08/2026"),
    ],
)
def test_invalid_documents_are_rejected(mutate):
    doc = copy.deepcopy(load_documents(form_codes={"INC-24"})[0])
    mutate(doc)

    with pytest.raises(DefinitionError):
        validate_document(doc, "INC-24/definition.json")


def test_definitions_root_points_at_the_repository_folder():
    assert (DEFINITIONS_ROOT / "README.md").exists()
