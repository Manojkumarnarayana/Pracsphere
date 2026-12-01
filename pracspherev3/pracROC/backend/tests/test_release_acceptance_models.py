from decimal import Decimal
from uuid import uuid4

from app.models.release_acceptance import ReleaseAcceptance
from app.models.release_acceptance_criterion import ReleaseAcceptanceCriterion
from app.models.release_acceptance_decision import ReleaseAcceptanceDecision
from app.models.release_acceptance_evidence import ReleaseAcceptanceEvidence


def test_release_acceptance_is_tenant_scoped():
    tenant_id = uuid4()

    row = ReleaseAcceptance(
        tenant_id=tenant_id,
        acceptance_code="REL-001",
        release_reference="2026.10.02",
        environment="PRODUCTION",
        acceptance_score=Decimal("98"),
    )

    assert row.tenant_id == tenant_id


def test_release_acceptance_criterion_links_acceptance():
    acceptance_id = uuid4()

    row = ReleaseAcceptanceCriterion(
        tenant_id=uuid4(),
        acceptance_id=acceptance_id,
        criterion_code="FUNC-001",
        criterion_name="Critical filing workflow passes UAT",
        category="FUNCTIONAL",
    )

    assert row.acceptance_id == acceptance_id


def test_release_acceptance_decision_links_acceptance():
    acceptance_id = uuid4()

    row = ReleaseAcceptanceDecision(
        tenant_id=uuid4(),
        acceptance_id=acceptance_id,
        decision_type="FINAL_SIGNOFF",
    )

    assert row.acceptance_id == acceptance_id


def test_release_acceptance_evidence_links_acceptance():
    acceptance_id = uuid4()

    row = ReleaseAcceptanceEvidence(
        tenant_id=uuid4(),
        acceptance_id=acceptance_id,
        evidence_type="UAT",
        evidence_name="UAT Summary",
    )

    assert row.acceptance_id == acceptance_id
