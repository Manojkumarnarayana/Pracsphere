from datetime import date
from decimal import Decimal

import pytest
from fastapi import HTTPException
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db.session import get_db
from app.db.base import Base
from app.core.auth import AuthenticatedUser, FinanceMembership, require_finance_user
from app.main import app
from app.models.finance import JournalProposal, StagedTransaction
from app.schemas.finance import JournalLineCreate, JournalProposalCreate, StagedTransactionCreate
from app.services.finance_foundation_service import (
    create_journal_proposal,
    create_staged_transaction,
    control_tower_counts,
    journal_totals,
    list_staged_transactions,
    resolve_company,
    transition_staged_transaction,
)


SCHEMA_MAP = {"core": None, "audit": None, "staging": None, "accounting": None, "close": None, "receivables": None, "payables": None, "procurement": None, "costing": None, "manufacturing": None, "banking": None, "treasury": None, "payroll": None, "reconciliation": None, "schedules": None, "assets": None, "consolidation": None, "analytics": None, "reporting": None, "direct_tax": None, "gst_compliance": None, "controls": None, "automation": None, "assistant": None, "sync_control": None, "integrations": None, "auth": None, "tally": None, "schedules": None, "assets": None, "consolidation": None, "assets": None, "consolidation": None, "consolidation": None}
TENANT = ("org-1", "Test Organisation")


@pytest.mark.asyncio
async def test_finance_auth_rejects_missing_bearer_token() -> None:
    with pytest.raises(HTTPException) as caught:
        await require_finance_user(None)
    assert caught.value.status_code == 401


def proposal(debit: str, credit: str) -> JournalProposalCreate:
    return JournalProposalCreate(
        company="Alpha Ltd",
        journal_date=date(2026, 8, 18),
        source="test",
        lines=[
            JournalLineCreate(ledger="Expense", debit=Decimal(debit), credit=Decimal("0")),
            JournalLineCreate(ledger="Payable", debit=Decimal("0"), credit=Decimal(credit)),
        ],
    )


def test_journal_totals_preserve_decimal_precision() -> None:
    debit, credit = journal_totals(proposal("100.1234", "100.1234"))
    assert debit == credit == Decimal("100.1234")


@pytest.mark.asyncio
async def test_unbalanced_journal_is_retained_as_validation_failure() -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", execution_options={"schema_translate_map": SCHEMA_MAP})
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    async with sessions() as session:
        created = await create_journal_proposal(
            session, proposal("100", "99"), "tester", *TENANT
        )
        assert created.status == "validation_failed"
        assert created.validation_errors
    await engine.dispose()


@pytest.mark.asyncio
async def test_staging_queries_are_company_isolated() -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", execution_options={"schema_translate_map": SCHEMA_MAP})
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    async with sessions() as session:
        for company in ("Alpha Ltd", "Beta Ltd"):
            await create_staged_transaction(
                session,
                StagedTransactionCreate(
                    company=company,
                    source="test",
                    transaction_type="invoice",
                    transaction_date=date(2026, 8, 18),
                    amount=Decimal("10.00"),
                ),
                "tester",
                *TENANT,
            )
        alpha = await list_staged_transactions(session, "Alpha Ltd", None, *TENANT)
        beta = await list_staged_transactions(session, "Beta Ltd", None, *TENANT)
        assert len(alpha) == len(beta) == 1
        assert alpha[0].company_id != beta[0].company_id
    await engine.dispose()


@pytest.mark.asyncio
async def test_staging_validation_requires_proposed_ledger() -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", execution_options={"schema_translate_map": SCHEMA_MAP})
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    async with sessions() as session:
        staged = await create_staged_transaction(
            session,
            StagedTransactionCreate(
                company="Alpha Ltd",
                source="test",
                transaction_type="invoice",
                transaction_date=date(2026, 8, 18),
                amount=Decimal("10.00"),
            ),
            "tester",
            *TENANT,
        )
        await transition_staged_transaction(
            session, "Alpha Ltd", staged.id, "classified", "tester", None, *TENANT
        )
        with pytest.raises(ValueError, match="proposed ledger"):
            await transition_staged_transaction(
                session, "Alpha Ltd", staged.id, "validated", "tester", None, *TENANT
            )
        refreshed = (
            await list_staged_transactions(session, "Alpha Ltd", None, *TENANT)
        )[0]
        assert refreshed.status == "classified"
        assert refreshed.validation_result == {
            "valid": False,
            "errors": ["A proposed ledger is required before validation."],
        }
    await engine.dispose()


@pytest.mark.asyncio
async def test_same_named_companies_are_organisation_isolated() -> None:
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        execution_options={"schema_translate_map": SCHEMA_MAP},
    )
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    async with sessions() as session:
        await create_staged_transaction(
            session,
            StagedTransactionCreate(
                company="Shared Name",
                source="tenant-one",
                transaction_type="invoice",
                transaction_date=date(2026, 8, 18),
                amount=Decimal("10.00"),
            ),
            "tester",
            "org-1",
            "Organisation One",
        )
        assert await list_staged_transactions(
            session, "Shared Name", None, "org-2", "Organisation Two"
        ) == []
    await engine.dispose()


@pytest.mark.asyncio
async def test_control_tower_conditional_counts() -> None:
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        execution_options={"schema_translate_map": SCHEMA_MAP},
    )
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    async with sessions() as session:
        company = await resolve_company(session, "Alpha Ltd", *TENANT)
        session.add_all(
            [
                StagedTransaction(
                    organisation_id=company.organisation_id,
                    company_id=company.id,
                    source="test",
                    transaction_type="invoice",
                    transaction_date=date(2026, 8, 18),
                    amount=Decimal("10"),
                    status="review_required",
                    approval_status="pending_approval",
                ),
                StagedTransaction(
                    organisation_id=company.organisation_id,
                    company_id=company.id,
                    source="test",
                    transaction_type="invoice",
                    transaction_date=date(2026, 8, 18),
                    amount=Decimal("20"),
                    status="ready_to_post",
                ),
                JournalProposal(
                    organisation_id=company.organisation_id,
                    company_id=company.id,
                    journal_date=date(2026, 8, 18),
                    source="test",
                    status="pending_approval",
                ),
                JournalProposal(
                    organisation_id=company.organisation_id,
                    company_id=company.id,
                    journal_date=date(2026, 8, 18),
                    source="test",
                    status="validation_failed",
                ),
            ]
        )
        await session.commit()

        assert await control_tower_counts(session, company) == {
            "review_required": 1,
            "ready_to_post": 1,
            "pending_approvals": 2,
            "journal_exceptions": 1,
        }
    await engine.dispose()


@pytest.mark.asyncio
async def test_staging_api_enforces_company_filter() -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", execution_options={"schema_translate_map": SCHEMA_MAP})
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    sessions = async_sessionmaker(engine, expire_on_commit=False)

    async def test_db():
        async with sessions() as session:
            yield session

    app.dependency_overrides[get_db] = test_db
    app.dependency_overrides[require_finance_user] = lambda: AuthenticatedUser(
        id="test-user", username="tester", finance_memberships=[FinanceMembership(
            organisation_id="1", organisation_name="Test", role="owner",
            permissions=["*"], companies=["*"]
        )]
    )
    try:
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.post(
                "/api/staging",
                json={
                    "company": "Alpha Ltd",
                    "source": "api-test",
                    "transaction_type": "invoice",
                    "transaction_date": "2026-08-18",
                    "amount": "125.5000",
                    "currency": "INR",
                },
            )
            assert response.status_code == 201
            alpha = await client.get("/api/staging", params={"company": "Alpha Ltd"})
            beta = await client.get("/api/staging", params={"company": "Beta Ltd"})
            assert len(alpha.json()) == 1
            assert beta.json() == []
    finally:
        app.dependency_overrides.clear()
        await engine.dispose()
