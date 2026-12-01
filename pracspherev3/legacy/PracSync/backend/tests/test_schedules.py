from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db.base import Base
from app.models.finance import JournalProposal
from app.models.phase2 import ClosePeriod
from app.models.schedules import ScheduleLine
from app.schemas.phase2 import ClosePeriodCreate
from app.schemas.schedules import CloseOutRequest, ScheduleCreate
from app.services.phase2_service import create_period, set_period_lock, signoff_period
from app.services.schedules_service import close_out, create_schedule, get_schedule, post_line
from app.api.schedules import schedule_with_lines, line_read

SCHEMA_MAP = {"core": None, "audit": None, "staging": None, "accounting": None,
              "close": None, "receivables": None, "payables": None, "procurement": None,
              "costing": None, "manufacturing": None, "banking": None, "treasury": None,
              "payroll": None, "reconciliation": None, "schedules": None, "assets": None, "consolidation": None, "analytics": None, "reporting": None, "direct_tax": None, "gst_compliance": None, "controls": None, "automation": None, "assistant": None, "sync_control": None, "integrations": None, "auth": None, "tally": None, "assets": None, "consolidation": None, "consolidation": None}
TENANT = ("org-1", "Test Org")


async def database():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:",
                                 execution_options={"schema_translate_map": SCHEMA_MAP})
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    return engine, async_sessionmaker(engine, expire_on_commit=False)


def payload(schedule_type: str, amount="1000", periods=3):
    return ScheduleCreate(
        company="Alpha", name=f"Test {schedule_type}", schedule_type=schedule_type,
        total_amount=Decimal(amount), start_period=date(2026, 8, 1),
        number_of_periods=periods if schedule_type in {"prepaid", "deferred-revenue", "advance"} else None,
        balance_sheet_ledger="Balance Sheet Ledger", profit_loss_ledger="P&L Ledger",
        source_entity_type="employee_advance" if schedule_type == "advance" else None,
        source_entity_id="missing" if schedule_type == "advance" else None,
    )


@pytest.mark.asyncio
async def test_prepaid_split_posting_and_period_lock():
    engine, factory = await database()
    async with factory() as session:
        schedule = await create_schedule(session, payload("prepaid"), "maker", *TENANT)
        _, lines = await get_schedule(session, "Alpha", schedule.id, *TENANT)
        assert schedule_with_lines(schedule, lines).lines[0].effective_status is not None
        assert line_read(lines[0]).schedule_id == schedule.id
        assert [line.amount for line in lines] == [Decimal("333.3300"), Decimal("333.3300"), Decimal("333.3400")]
        assert (schedule.debit_ledger, schedule.credit_ledger) == ("P&L Ledger", "Balance Sheet Ledger")
        period = await create_period(session, ClosePeriodCreate(
            company="Alpha", period_start=date(2026, 8, 1), period_end=date(2026, 8, 31),
            target_close_date=date(2026, 9, 5)), "maker", *TENANT)
        with pytest.raises(ValueError, match="unposted schedule"):
            await set_period_lock(session, "Alpha", period.id, "locked", "month close", "maker", *TENANT)
        posted = await post_line(session, "Alpha", lines[0].id, "maker", *TENANT)
        journal = await session.scalar(select(JournalProposal).where(JournalProposal.id == posted.posted_journal_id))
        await session.refresh(journal, attribute_names=["lines"])
        assert journal.source == "schedule"
        assert journal.lines[0].ledger == "P&L Ledger" and journal.lines[0].debit == Decimal("333.3300")
        # Locking also needs the three close sign-offs (any order, different people: maker-checker).
        with pytest.raises(ValueError, match="prepared, reviewed, certified"):
            await set_period_lock(session, "Alpha", period.id, "locked", "month close", "maker", *TENANT)
        for stage, who in (("certified", "partner"), ("prepared", "maker"), ("reviewed", "checker")):
            await signoff_period(session, "Alpha", period.id, stage, "month close", who, *TENANT)
        await set_period_lock(session, "Alpha", period.id, "locked", "month close", "maker", *TENANT)
        await session.refresh(posted)
        assert posted.is_locked is True
    await engine.dispose()


@pytest.mark.asyncio
async def test_accrual_reverses_and_provision_rolls_then_closes():
    engine, factory = await database()
    async with factory() as session:
        accrual = await create_schedule(session, payload("accrual", periods=None), "maker", *TENANT)
        _, accrual_lines = await get_schedule(session, "Alpha", accrual.id, *TENANT)
        assert [line.line_kind for line in accrual_lines] == ["accrual", "reversal"]
        reversal = await post_line(session, "Alpha", accrual_lines[1].id, "maker", *TENANT)
        reverse_journal = await session.scalar(select(JournalProposal).where(JournalProposal.id == reversal.posted_journal_id))
        await session.refresh(reverse_journal, attribute_names=["lines"])
        assert reverse_journal.lines[0].ledger == "Balance Sheet Ledger"

        provision = await create_schedule(session, payload("provision", periods=None), "maker", *TENANT)
        _, provision_lines = await get_schedule(session, "Alpha", provision.id, *TENANT)
        await post_line(session, "Alpha", provision_lines[0].id, "maker", *TENANT)
        _, rolled_lines = await get_schedule(session, "Alpha", provision.id, *TENANT)
        assert len(rolled_lines) == 2 and rolled_lines[1].status == "pending"
        closed, closed_lines = await close_out(
            session, "Alpha", provision.id,
            CloseOutRequest(posting_date=date(2026, 9, 15), release_amount=Decimal("250"), notes="resolved"),
            "maker", *TENANT)
        assert closed.status == "closed"
        assert any(line.line_kind == "closeout" and line.status == "posted" for line in closed_lines)
        assert any(line.status == "cancelled" for line in closed_lines)
    await engine.dispose()


@pytest.mark.asyncio
async def test_advance_must_link_to_existing_ledger_source():
    engine, factory = await database()
    async with factory() as session:
        with pytest.raises(LookupError, match="advance source"):
            await create_schedule(session, payload("advance"), "maker", *TENANT)
    await engine.dispose()
