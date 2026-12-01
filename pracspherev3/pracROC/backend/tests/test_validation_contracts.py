from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.schemas.observability import ObservabilityServiceCreate
from app.schemas.production_readiness import ProductionReadinessAssessmentCreate
from app.schemas.release_acceptance import ReleaseAcceptanceCreate


def test_observability_uptime_rejects_above_100():
    with pytest.raises(ValidationError):
        ObservabilityServiceCreate(
            service_code="API",
            service_name="API",
            uptime_percent=Decimal("101"),
        )


def test_production_readiness_score_rejects_above_100():
    with pytest.raises(ValidationError):
        ProductionReadinessAssessmentCreate(
            assessment_code="RC1",
            release_reference="rc1",
            environment="PRODUCTION",
            readiness_score=Decimal("100.1"),
        )


def test_release_acceptance_score_rejects_negative():
    with pytest.raises(ValidationError):
        ReleaseAcceptanceCreate(
            acceptance_code="REL1",
            release_reference="rel1",
            environment="PRODUCTION",
            acceptance_score=Decimal("-1"),
        )
