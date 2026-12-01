from pathlib import Path


def test_release_acceptance_api_filters_tenant():
    text = Path("app/api/v1/release_acceptance.py").read_text(encoding="utf-8")

    assert "ReleaseAcceptance.tenant_id == context.tenant.id" in text
    assert "ReleaseAcceptanceCriterion.tenant_id == context.tenant.id" in text
    assert "ReleaseAcceptanceDecision.tenant_id == context.tenant.id" in text
    assert "ReleaseAcceptanceEvidence.tenant_id == context.tenant.id" in text
    assert "ReleaseAcceptanceHistory.tenant_id == context.tenant.id" in text
