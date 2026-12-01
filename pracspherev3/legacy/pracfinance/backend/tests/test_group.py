from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.modules.group.schemas import (
    EliminationEntryCreate,
    GroupEntityCreate,
    IntercompanyPairCreate,
)


def test_group_ownership_bounds():
    with pytest.raises(ValidationError):
        GroupEntityCreate(
            legal_entity_id="entity",
            ownership_pct=Decimal("101"),
        )


def test_group_ownership_must_be_positive():
    with pytest.raises(ValidationError):
        GroupEntityCreate(
            legal_entity_id="entity",
            ownership_pct=Decimal("0"),
        )


def test_intercompany_pair_requires_distinct_entities():
    with pytest.raises(ValidationError):
        IntercompanyPairCreate(
            entity_a_id="entity-1",
            entity_b_id="entity-1",
        )


def test_elimination_requires_positive_amount():
    with pytest.raises(ValidationError):
        EliminationEntryCreate(
            effective_date=date(2026, 9, 27),
            description="Eliminate IC",
            debit_group_account_code="1000",
            credit_group_account_code="2000",
            amount=Decimal("0"),
        )


def test_elimination_accounts_must_differ():
    with pytest.raises(ValidationError):
        EliminationEntryCreate(
            effective_date=date(2026, 9, 27),
            description="Eliminate IC",
            debit_group_account_code="1000",
            credit_group_account_code="1000",
            amount=Decimal("100"),
        )
