from app.modules.cmdb.schema import CICreate, RelationshipCreate
from app.modules.observability.schema import OpsEventCreate
from app.modules.observability.service import make_fingerprint
from app.modules.slo.schema import SLOCreate


def test_ci_schema():
    ci = CICreate(
        name="PracSupport API",
        key="APP-PRACSUPPORT-API",
        ci_class="application_service",
        criticality=1,
    )
    assert ci.status == "active"
    assert ci.criticality == 1


def test_relationship_schema():
    relationship = RelationshipCreate(
        source_key="APP-A",
        target_key="DB-A",
        relationship_type="depends_on",
    )
    assert relationship.relationship_type == "depends_on"


def test_slo_schema():
    slo = SLOCreate(
        key="APP-AVAILABILITY",
        name="Application Availability",
        service_ci_key="APP-A",
        indicator_type="availability",
        target_percent=99.9,
    )
    assert slo.window_days == 30


def test_ops_fingerprint_stable():
    event = OpsEventCreate(
        source="monitor",
        event_key="cpu-high",
        severity="major",
        ci_key="APP-A",
        message="CPU high",
    )
    first = make_fingerprint(event)
    second = make_fingerprint(event)
    assert first == second
    assert len(first) == 32