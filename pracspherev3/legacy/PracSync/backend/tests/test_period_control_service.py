from contextlib import asynccontextmanager
from datetime import date

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db.base import Base
from app.schemas.phase2 import ClosePeriodCreate
from app.services import period_control_service as service
from app.services.finance_foundation_service import resolve_company
from app.services.phase2_service import create_period

SCHEMA_MAP = {"core": None, "audit": None, "staging": None, "accounting": None, "close": None, "receivables": None,
              "payables": None, "procurement": None, "costing": None, "manufacturing": None, "banking": None,
              "treasury": None, "payroll": None, "reconciliation": None, "schedules": None, "assets": None,
              "consolidation": None, "analytics": None, "reporting": None, "direct_tax": None, "gst_compliance": None,
              "controls": None, "automation": None, "assistant": None, "sync_control": None, "integrations": None,
              "auth": None, "tally": None}
TENANT = ("org-1", "Test Organisation")


@asynccontextmanager
async def new_session():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", execution_options={"schema_translate_map": SCHEMA_MAP})
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    async with sessions() as session:
        yield session
    await engine.dispose()


async def _make_period(session, company="Alpha"):
    await resolve_company(session, company, *TENANT)
    await session.commit()
    period = await create_period(
        session,
        ClosePeriodCreate(company=company, period_start=date(2026, 3, 1), period_end=date(2026, 3, 31),
                          target_close_date=date(2026, 4, 5)),
        "controller", *TENANT,
    )
    assert period.period_status == "open"
    return period


@pytest.mark.asyncio
async def test_valid_transition_chain_and_lock_sync():
    async with new_session() as session:
        period = await _make_period(session)

        with pytest.raises(service.InvalidTransitionError):
            await service.transition_period(session, "Alpha", period.id, "final_closed", "skip ahead", "controller", *TENANT)

        step1 = await service.transition_period(session, "Alpha", period.id, "closing_in_progress", "start close", "controller", *TENANT)
        assert step1.period_status == "closing_in_progress" and step1.lock_status == "unlocked"

        step2 = await service.transition_period(session, "Alpha", period.id, "soft_closed", "soft close", "controller", *TENANT)
        assert step2.period_status == "soft_closed" and step2.lock_status == "locked"

        step3 = await service.transition_period(session, "Alpha", period.id, "final_closed", "final close", "controller", *TENANT)
        assert step3.period_status == "final_closed" and step3.lock_status == "locked"

        with pytest.raises(service.InvalidTransitionError):
            await service.transition_period(session, "Alpha", period.id, "open", "silent reopen", "controller", *TENANT)

        history = await service.list_close_history(session, "Alpha", *TENANT, period_id=period.id)
        assert [row.to_status for row in reversed(history)] == ["closing_in_progress", "soft_closed", "final_closed"]
        assert all(row.actor == "controller" for row in history)


@pytest.mark.asyncio
async def test_guard_posting_default_matrix():
    async with new_session() as session:
        period = await _make_period(session)
        co = await resolve_company(session, "Alpha", *TENANT)

        await service.guard_posting_for_company(session, co.id, "sales", date(2026, 3, 15))

        await service.transition_period(session, "Alpha", period.id, "closing_in_progress", "start", "controller", *TENANT)
        await service.guard_posting_for_company(session, co.id, "sales", date(2026, 3, 15))

        await service.transition_period(session, "Alpha", period.id, "soft_closed", "soft close", "controller", *TENANT)
        with pytest.raises(service.PeriodClosedError):
            await service.guard_posting_for_company(session, co.id, "sales", date(2026, 3, 15))
        with pytest.raises(service.PeriodClosedError):
            await service.guard_posting_for_company(session, co.id, "receipts", date(2026, 3, 15))
        await service.guard_posting_for_company(session, co.id, "receipts", date(2026, 3, 15), allow_controlled=True)

        await service.transition_period(session, "Alpha", period.id, "final_closed", "final close", "controller", *TENANT)
        with pytest.raises(service.PeriodClosedError):
            await service.guard_posting_for_company(session, co.id, "sales", date(2026, 3, 15))
        with pytest.raises(service.PeriodClosedError):
            await service.guard_posting_for_company(session, co.id, "sales", date(2026, 3, 15), allow_controlled=True)

        await service.guard_posting_for_company(session, co.id, "sales", date(2026, 4, 10))


@pytest.mark.asyncio
async def test_guard_posting_by_name_matches_unmanaged_company_pass_through():
    async with new_session() as session:
        await service.guard_posting_by_name(session, "Unknown Co", "sales", date(2026, 3, 15))
        await service.guard_posting_by_name(session, None, "sales", date(2026, 3, 15))


@pytest.mark.asyncio
async def test_posting_matrix_override():
    async with new_session() as session:
        await resolve_company(session, "Alpha", *TENANT)
        await session.commit()
        row = await service.set_posting_rule(session, "Alpha", "sales", "soft_closed", "allowed", "controller", *TENANT)
        assert row.action == "allowed"

        matrix = await service.get_posting_matrix(session, "Alpha", *TENANT)
        sales_row = next(item for item in matrix if item["voucher_type"] == "sales")
        assert sales_row["statuses"]["soft_closed"] == "allowed"
        assert sales_row["statuses"]["final_closed"] == "blocked"


@pytest.mark.asyncio
async def test_checklist_seed_and_progress():
    async with new_session() as session:
        period = await _make_period(session)
        co = await resolve_company(session, "Alpha", *TENANT)

        created = await service.seed_checklist(session, "Alpha", period.id, "controller", *TENANT)
        assert len(created) == len(service.CHECKLIST_SEED)

        again = await service.seed_checklist(session, "Alpha", period.id, "controller", *TENANT)
        assert again == []

        progress = await service.checklist_progress(session, co, period.id)
        assert progress["total"] == len(service.CHECKLIST_SEED)
        assert progress["complete"] == 0
        assert progress["percent"] == 0.0
        assert progress["critical_count"] > 0


@pytest.mark.asyncio
async def test_final_close_blocked_by_incomplete_checklist():
    async with new_session() as session:
        period = await _make_period(session)
        await service.seed_checklist(session, "Alpha", period.id, "controller", *TENANT)
        await service.transition_period(session, "Alpha", period.id, "closing_in_progress", "start", "controller", *TENANT)
        with pytest.raises(service.InvalidTransitionError):
            await service.transition_period(session, "Alpha", period.id, "soft_closed", "soft close", "controller", *TENANT)

        forced = await service.transition_period(session, "Alpha", period.id, "soft_closed", "soft close (override)",
                                                  "controller", *TENANT, override=True)
        assert forced.period_status == "soft_closed"


@pytest.mark.asyncio
async def test_reopen_request_lifecycle():
    async with new_session() as session:
        period = await _make_period(session)

        with pytest.raises(ValueError):
            await service.request_reopen(session, "Alpha", period.id, "too early", "controller", *TENANT)

        await service.transition_period(session, "Alpha", period.id, "closing_in_progress", "start", "controller", *TENANT)
        await service.transition_period(session, "Alpha", period.id, "soft_closed", "soft close", "controller", *TENANT, override=True)
        await service.transition_period(session, "Alpha", period.id, "final_closed", "final close", "controller", *TENANT, override=True)

        request = await service.request_reopen(session, "Alpha", period.id, "auditor adjustment", "controller", *TENANT)
        assert request.status == "pending"

        approved = await service.decide_reopen(session, "Alpha", request.id, True, "approved for adjustment", "approver", *TENANT)
        assert approved.status == "approved"

        reopened_requests = await service.list_reopen_requests(session, "Alpha", *TENANT, status="approved")
        assert len(reopened_requests) == 1

        refreshed_period = await service.get_period_detail(session, "Alpha", period.id, *TENANT)
        assert refreshed_period["period"].period_status == "reopened"

        with pytest.raises(ValueError):
            await service.decide_reopen(session, "Alpha", request.id, False, "too late", "approver", *TENANT)
