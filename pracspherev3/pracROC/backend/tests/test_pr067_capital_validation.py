"""PR-067 issue 8: inconsistent capital is rejected everywhere it can be entered, with field-level messages."""

from decimal import Decimal

import pytest

from app.services.capital_validation import capital_problems, inr, parse_money
from tests.pr067_world import close_world, make_world


@pytest.fixture
def world():
    w = make_world()
    try:
        yield w
    finally:
        close_world()


def fields(response):
    return {item["field"] for item in response.json()["detail"]["fields"]}


def test_parse_money_indian_format_and_junk():
    assert parse_money("1,00,000") == Decimal("100000")
    assert parse_money("₹ 10,00,000.50") == Decimal("1000000.50")
    assert parse_money("") is None
    with pytest.raises(ValueError):
        parse_money("ten lakh")
    assert inr(Decimal("1000000")) == "Rs.10,00,000"


def test_rules():
    assert capital_problems({"authorised_capital": "100000", "paid_up_capital": "100000"}) == []
    assert [p.field for p in capital_problems({"authorised_capital": "100000", "paid_up_capital": "200000"})] == ["paid_up_capital"]
    assert [p.field for p in capital_problems({"authorised_capital": "-5"})] == ["authorised_capital"]
    assert [p.field for p in capital_problems({"authorised_capital": "0"})] == ["authorised_capital"]
    assert [p.field for p in capital_problems({"equity_face_value": "0"})] == ["equity_face_value"]
    # 10,000 shares of Rs.10 is Rs.1,00,000 issued; 9,000 shares is not.
    ok = {"authorised_capital": 100000, "issued_capital": 100000, "equity_face_value": 10, "equity_share_count": "10000"}
    assert capital_problems(ok) == []
    assert [p.field for p in capital_problems(ok | {"equity_share_count": "9000"})] == ["equity_share_count"]


def test_create_entity_rejects_paid_up_above_authorised(world):
    response = world.call("POST", "/entities", json={"legal_name": "ZZZ DEMO QA RETEST CREATION 01NOV2026 PRIVATE LIMITED", "entity_type": "COMPANY",
                                                     "authorised_capital": "1,00,000", "paid_up_capital": "2,00,000"})
    assert response.status_code == 422, response.text
    assert fields(response) == {"paid_up_capital"}
    assert "cannot be more than authorised capital" in response.json()["detail"]["errors"][0]


def test_create_entity_accepts_dummy_figures(world):
    response = world.call("POST", "/entities", json={"legal_name": "ZZZ DEMO QA RETEST CREATION 01NOV2026 PRIVATE LIMITED", "entity_type": "COMPANY",
                                                     "authorised_capital": "1,00,000", "paid_up_capital": "1,00,000"})
    assert response.status_code == 201, response.text


def test_edit_entity_checks_merged_values(world):
    assert world.call("PATCH", world.entity_path, json={"authorised_capital": "100000", "paid_up_capital": "100000"}).status_code == 200
    # Raising only paid-up above the stored authorised capital is caught.
    response = world.call("PATCH", world.entity_path, json={"paid_up_capital": "200000"})
    assert response.status_code == 422
    assert fields(response) == {"paid_up_capital"}
    response = world.call("PATCH", world.entity_path, json={"authorised_capital": "abc"})
    assert response.status_code == 422 and fields(response) == {"authorised_capital"}


def test_company_capital_profile_rejects_hierarchy_breach(world):
    response = world.call("PUT", f"{world.entity_path}/company-capital-profile",
                          json={"authorised_capital": "100000", "issued_capital": "100000", "subscribed_capital": "100000", "paid_up_capital": "200000"})
    assert response.status_code == 422
    assert "paid_up_capital" in fields(response)
    ok = world.call("PUT", f"{world.entity_path}/company-capital-profile",
                    json={"authorised_capital": "100000", "issued_capital": "100000", "subscribed_capital": "100000", "paid_up_capital": "100000",
                          "equity_face_value": "10", "equity_share_count": "10000"})
    assert ok.status_code == 200, ok.text


def test_share_capital_profile_create_and_edit(world):
    bad = world.call("POST", "/share-capital", json={"entity_id": str(world.ids["entity"]), "authorised_capital": "100000", "paid_up_capital": "200000"})
    assert bad.status_code == 422 and fields(bad) == {"paid_up_capital"}
    good = world.call("POST", "/share-capital", json={"entity_id": str(world.ids["entity"]), "authorised_capital": "100000", "issued_capital": "100000",
                                                      "subscribed_capital": "100000", "paid_up_capital": "100000"})
    assert good.status_code == 201, good.text
    edit = world.call("PATCH", f"/share-capital/{good.json()['id']}", json={"authorised_capital": "50000"})
    assert edit.status_code == 422
    assert fields(edit) == {"issued_capital", "subscribed_capital", "paid_up_capital"}
