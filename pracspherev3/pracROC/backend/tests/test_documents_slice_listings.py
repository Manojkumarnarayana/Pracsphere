import json
import uuid
from types import SimpleNamespace

from app.api.v1.mca_intelligence import list_entity_sync_states
from app.api.v1.regulatory_updates import list_all_impacts
from app.api.v1.schemes import list_all_scheme_entities
from app.core.tenancy import TenantContext


class FakeResult:
    def __init__(self, rows):
        self._rows = rows

    def scalars(self):
        return self

    def all(self):
        return list(self._rows)


class FakeSession:
    def __init__(self, results=()):
        self._results = list(results)
        self.statements = []

    def execute(self, statement):
        self.statements.append(statement)
        return FakeResult(self._results.pop(0))


def make_context(role="member"):
    return TenantContext(
        tenant=SimpleNamespace(id=uuid.uuid4()),
        membership_role=role,
    )


def impacts(db, context, **overrides):
    arguments = dict(
        update_id=None,
        entity_id=None,
        module_code=None,
        impact_type=None,
        owner_reference=None,
        implementation_status=None,
        action_required=None,
        db=db,
        context=context,
    )
    arguments.update(overrides)
    return list_all_impacts(**arguments)


def test_impact_register_is_scoped_to_the_callers_tenant():
    context = make_context()
    db = FakeSession([[]])

    assert impacts(db, context) == []

    compiled = db.statements[0].compile()
    assert "regulatory_update_impacts.tenant_id" in str(compiled)
    assert context.tenant.id in compiled.params.values()


def test_impact_register_applies_filters():
    context = make_context()
    db = FakeSession([[]])
    update_id = uuid.uuid4()
    entity_id = uuid.uuid4()

    impacts(
        db,
        context,
        update_id=update_id,
        entity_id=entity_id,
        module_code="director_compliance",
        implementation_status="in_progress",
        owner_reference="Priya Sharma",
        action_required=True,
    )

    compiled = db.statements[0].compile()
    sql = str(compiled)
    values = set(compiled.params.values())

    assert "regulatory_update_impacts.update_id" in sql
    assert "regulatory_update_impacts.entity_id" in sql
    assert "regulatory_update_impacts.action_required IS true" in sql
    assert {update_id, entity_id, "DIRECTOR_COMPLIANCE", "IN_PROGRESS", "Priya Sharma"} <= values


def test_scheme_entity_register_is_scoped_and_filterable():
    context = make_context()
    db = FakeSession([[]])
    scheme_id = uuid.uuid4()

    assert (
        list_all_scheme_entities(
            scheme_id=scheme_id,
            entity_id=None,
            entity_role="eligible",
            db=db,
            context=context,
        )
        == []
    )

    compiled = db.statements[0].compile()
    values = set(compiled.params.values())
    assert "scheme_entities.tenant_id" in str(compiled)
    assert {context.tenant.id, scheme_id, "ELIGIBLE"} <= values


def make_entity(**overrides):
    values = dict(
        id=uuid.uuid4(),
        legal_name="ABC Private Limited",
        entity_type="COMPANY",
        status="ACTIVE",
        cin="U72200TG2018PTC123456",
        llpin=None,
        fcrn=None,
        roc_jurisdiction="RoC-Hyderabad",
        authorised_capital="1000000",
        paid_up_capital="250000",
        email="info@abc.example",
        pan=None,
        gstin=None,
    )
    values.update(overrides)
    return SimpleNamespace(**values)


def test_sync_states_report_fields_that_differ_from_the_mca_snapshot():
    context = make_context()
    synced = make_entity()
    never_synced = make_entity(legal_name="XYZ LLP", entity_type="LLP", cin=None, llpin="AAB-1234")
    state = SimpleNamespace(
        entity_id=synced.id,
        sync_status="SYNCED",
        last_synced_at=None,
        last_source="MANUAL",
        last_error=None,
        raw_snapshot_json=json.dumps(
            {
                "legal_name": "ABC Private Limited",
                "authorised_capital": "2000000",
                "email": None,
                "status": "ACTIVE",
            }
        ),
    )
    db = FakeSession([[synced, never_synced], [state], []])

    rows = list_entity_sync_states(entity_id=None, db=db, context=context)

    assert [row.entity_name for row in rows] == ["ABC Private Limited", "XYZ LLP"]

    first = rows[0]
    assert first.sync_status == "SYNCED"
    assert first.has_snapshot is True
    assert [(change.field, change.internal_value, change.mca_value) for change in first.changed_fields] == [
        ("authorised_capital", "1000000", "2000000")
    ]

    second = rows[1]
    assert second.sync_status == "NOT_SYNCED"
    assert second.identifier == "AAB-1234"
    assert second.has_snapshot is False
    assert second.changed_fields == []


def test_sync_states_only_read_the_callers_tenant():
    context = make_context()
    db = FakeSession([[make_entity()], [], []])

    list_entity_sync_states(entity_id=None, db=db, context=context)

    assert len(db.statements) == 3
    for statement in db.statements:
        compiled = statement.compile()
        assert "tenant_id" in str(compiled)
        assert context.tenant.id in compiled.params.values()


def test_sync_states_tolerate_a_corrupt_snapshot():
    context = make_context()
    entity = make_entity()
    state = SimpleNamespace(
        entity_id=entity.id,
        sync_status="FAILED",
        last_synced_at=None,
        last_source=None,
        last_error="Timed out",
        raw_snapshot_json="{not json",
    )
    db = FakeSession([[entity], [state], []])

    rows = list_entity_sync_states(entity_id=None, db=db, context=context)

    assert rows[0].sync_status == "FAILED"
    assert rows[0].last_error == "Timed out"
    assert rows[0].has_snapshot is False
    assert rows[0].changed_fields == []
