from tests.conftest import unscoped_tables
from app.modules.customer_outcomes.schema import (
    CustomerObjectiveCreate,
)
from app.modules.governed_resolution_plans.schema import (
    ResolutionPlanCreate,
)
from app.modules.knowledge_lifecycle.schema import (
    KnowledgeCandidateCreate,
)
from app.modules.major_incident_experience.schema import (
    CommunicationCadencePolicyUpsert,
)
from app.modules.observability_adapters.schema import (
    ObservabilityEventIngest,
)
from app.modules.service_ops_stream.schema import (
    StreamEventCreate,
)
from app.modules.service_topology_intelligence.schema import (
    BlastRadiusRequest,
)
from app.modules.support_workforce.schema import (
    AgentCapacityUpsert,
    ShiftTemplateUpsert,
)
from app.modules.swarm_workspace.schema import (
    SwarmRoomCreate,
)
from app.modules.tenancy.scope import TENANT_SCOPED_COLLECTIONS


def test_shift_template_schema():
    value = ShiftTemplateUpsert(
        key="APAC-DAY",
        name="APAC Day",
        timezone="Asia/Singapore",
        start_hour=8,
        end_hour=18,
    )

    assert value.active is True


def test_agent_capacity_schema():
    value = AgentCapacityUpsert(
        user_id="user-1",
        maximum_concurrency=5,
        current_workload=2,
    )

    assert value.maximum_concurrency == 5


def test_swarm_room_schema():
    value = SwarmRoomCreate(
        swarm_id="SWARM-1",
        case_id="CASE-1",
        title="Checkout incident swarm",
    )

    assert value.case_id == "CASE-1"


def test_cadence_schema():
    value = CommunicationCadencePolicyUpsert(
        key="MAJOR-30M",
        name="Major 30 minute updates",
        template_key="MAJOR-INCIDENT-CUSTOMER-UPDATE",
    )

    assert value.auto_draft is True


def test_customer_objective_schema():
    value = CustomerObjectiveCreate(
        customer_key="ACME",
        title="Increase adoption",
    )

    assert value.target_score == 100


def test_governed_resolution_defaults():
    value = ResolutionPlanCreate(
        case_id="CASE-1",
        title="Resolution plan",
        summary="Review and validate the proposed remediation.",
    )

    assert value.evidence_refs == []


def test_knowledge_duplicate_schema():
    value = KnowledgeCandidateCreate(
        title="Reset SSO",
        body="Steps to reset the customer SSO configuration.",
    )

    assert value.title == "Reset SSO"


def test_observability_adapter_schema():
    value = ObservabilityEventIngest(
        source="opentelemetry",
        event_type="slo.breached",
        service_key="CHECKOUT",
    )

    assert value.service_key == "CHECKOUT"


def test_blast_radius_schema():
    value = BlastRadiusRequest(
        root_service_key="CHECKOUT",
    )

    assert value.maximum_depth == 6


def test_stream_event_schema():
    value = StreamEventCreate(
        event_type="incident.updated",
    )

    assert value.category == "operations"


def test_revised_batch39_tenant_scoped():
    required = {
        "support_shift_templates",
        "support_shift_assignments",
        "support_agent_capacity",
        "support_workload_snapshots",
        "support_workforce_routing_decisions",
        "support_handoff_acknowledgements",
        "support_handoff_sla_events",
        "swarm_workspace_rooms",
        "swarm_workspace_threads",
        "swarm_workspace_tasks",
        "swarm_workspace_decisions",
        "swarm_workspace_presence",
        "swarm_workspace_summaries",
        "major_incident_audience_segments",
        "major_incident_audience_members",
        "incident_comm_cadence_policies",
        "incident_comm_cadence_events",
        "ebr_presentation_packs",
        "customer_objectives",
        "customer_milestones",
        "customer_outcome_scores",
        "customer_health_explanations",
        "customer_health_trends",
        "customer_risk_signals",
        "governed_resolution_plans",
        "governed_resolution_plan_steps",
        "governed_resolution_approvals",
        "governed_resolution_feedback",
        "knowledge_duplicate_candidates",
        "knowledge_article_versions",
        "knowledge_review_schedules",
        "knowledge_lifecycle_events",
        "observability_adapter_events",
        "incident_correlation_candidates",
        "service_topology_snapshots",
        "service_blast_radius_events",
        "service_customer_impact_overlays",
        "service_ops_stream_events",
        "service_ops_operator_presence",
    }

    missing = unscoped_tables(required)

    assert not missing, missing
