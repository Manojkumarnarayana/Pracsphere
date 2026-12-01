from decimal import Decimal
from uuid import uuid4

from app.models.financial_statement import FinancialStatement
from app.models.financial_statement_history import FinancialStatementHistory
from app.models.financial_statement_line import FinancialStatementLine


def test_financial_statement_is_tenant_scoped():
    tenant_id = uuid4()
    row = FinancialStatement(
        tenant_id=tenant_id,
        entity_id=uuid4(),
        financial_year_id=uuid4(),
        statement_type="BALANCE_SHEET",
        statement_name="Balance Sheet",
    )
    assert row.tenant_id == tenant_id


def test_financial_statement_line_links_statement():
    statement_id = uuid4()
    row = FinancialStatementLine(
        tenant_id=uuid4(),
        statement_id=statement_id,
        line_label="Revenue",
        current_value=Decimal("1000"),
    )
    assert row.statement_id == statement_id


def test_financial_statement_history_links_statement():
    statement_id = uuid4()
    row = FinancialStatementHistory(
        tenant_id=uuid4(),
        statement_id=statement_id,
        event_type="STATUS_CHANGED",
    )
    assert row.statement_id == statement_id
