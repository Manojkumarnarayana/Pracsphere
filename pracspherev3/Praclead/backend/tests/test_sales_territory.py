from types import SimpleNamespace

from app.sales.territory.models import (
    RepCapacitySnapshot,
    SalesTerritory,
    SalesTerritoryAssignment,
    TerritoryEntityMatch,
    TerritoryPerformanceSnapshot,
    TerritorySignal,
)
from app.sales.territory.service import (
    evaluate_geography_rules,
    evaluate_segment_rules,
    territory_match,
)


def test_territory_tables():

    assert (
        SalesTerritory.__tablename__
        == "sales_territories"
    )

    assert (
        SalesTerritoryAssignment.__tablename__
        == "sales_territory_assignments"
    )

    assert (
        TerritoryEntityMatch.__tablename__
        == "territory_entity_matches"
    )

    assert (
        RepCapacitySnapshot.__tablename__
        == "rep_capacity_snapshots"
    )

    assert (
        TerritoryPerformanceSnapshot.__tablename__
        == "territory_performance_snapshots"
    )

    assert (
        TerritorySignal.__tablename__
        == "territory_signals"
    )


def test_geography_rule_match():

    entity = SimpleNamespace(
        country="India",
        state="Telangana",
        city="Hyderabad",
        pincode="500081",
    )

    result = evaluate_geography_rules(
        entity,
        {
            "countries": [
                "India",
            ],
            "states": [
                "Telangana",
            ],
            "cities": [
                "Hyderabad",
            ],
        },
    )

    assert result[
        "eligible"
    ] is True

    assert result[
        "score"
    ] == 100


def test_segment_rule_match():

    entity = SimpleNamespace(
        lead_source="Google Ads",
        industry="Technology",
        company_size="51-200",
        service_interest="Audit",
        lead_value=250000,
        tags="priority,enterprise",
    )

    result = evaluate_segment_rules(
        entity,
        {
            "sources": [
                "Google Ads",
            ],
            "industries": [
                "Technology",
            ],
            "min_lead_value": 100000,
            "tags": [
                "enterprise",
            ],
        },
    )

    assert result[
        "eligible"
    ] is True


def test_territory_match_is_advisory_rule_result():

    territory = SimpleNamespace(
        status="active",
        effective_from=None,
        effective_to=None,
        geography_rules_json=(
            '{"cities":["Hyderabad"]}'
        ),
        segment_rules_json=(
            '{"industries":["Technology"]}'
        ),
    )

    entity = SimpleNamespace(
        city="Hyderabad",
        industry="Technology",
    )

    result = territory_match(
        territory,
        entity,
    )

    assert result[
        "eligible"
    ] is True
    assert result[
        "specificity"
    ] == 2