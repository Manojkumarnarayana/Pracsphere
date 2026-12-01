from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker,create_async_engine

from app.db.base import Base
from app.schemas.phase2 import ClosePeriodCreate,CloseTaskCreate,RecurringRuleCreate
from app.services.phase2_service import create_period,create_rule,create_task,generate_rule,set_task_status

SCHEMA_MAP={"core":None,"audit":None,"staging":None,"accounting":None,"close":None,"receivables":None,"payables":None,"procurement":None,"costing":None,"manufacturing":None,"banking":None,"treasury":None, "payroll": None, "reconciliation": None, "schedules": None, "assets": None, "consolidation": None, "analytics": None, "reporting": None, "direct_tax": None, "gst_compliance": None, "controls": None, "automation": None, "assistant": None, "sync_control": None, "integrations": None, "auth": None, "tally": None, "schedules": None, "assets": None, "consolidation": None, "assets": None, "consolidation": None, "consolidation": None}
TENANT=("org-1","Test Organisation")

async def session_factory():
    engine=create_async_engine("sqlite+aiosqlite:///:memory:",execution_options={"schema_translate_map":SCHEMA_MAP})
    async with engine.begin() as connection:await connection.run_sync(Base.metadata.create_all)
    return engine,async_sessionmaker(engine,expire_on_commit=False)

@pytest.mark.asyncio
async def test_close_dependency_blocks_downstream_completion():
    engine,sessions=await session_factory()
    async with sessions() as session:
        period=await create_period(session,ClosePeriodCreate(company="Alpha",period_start=date(2026,8,1),period_end=date(2026,8,31),target_close_date=date(2026,9,5)),"maker",*TENANT)
        first=await create_task(session,CloseTaskCreate(company="Alpha",period_id=period.id,title="Bank reconciliation",due_date=date(2026,9,2)),"maker",*TENANT)
        second=await create_task(session,CloseTaskCreate(company="Alpha",period_id=period.id,title="Balance sheet review",due_date=date(2026,9,3),dependency_ids=[first.id]),"maker",*TENANT)
        with pytest.raises(ValueError,match="blocked"):await set_task_status(session,"Alpha",second.id,"completed","early","maker",*TENANT)
        await set_task_status(session,"Alpha",first.id,"completed","done","maker",*TENANT)
        completed=await set_task_status(session,"Alpha",second.id,"completed","done","maker",*TENANT)
        assert completed.status=="completed"
    await engine.dispose()

@pytest.mark.asyncio
async def test_recurring_rule_generates_balanced_proposal():
    engine,sessions=await session_factory()
    async with sessions() as session:
        rule=await create_rule(session,RecurringRuleCreate(company="Alpha",name="Monthly rent",frequency="monthly",start_date=date(2026,4,1),posting_day=1,debit_ledger="Rent",credit_ledger="Payable",amount=Decimal("1000.25")),"maker",*TENANT)
        journal=await generate_rule(session,"Alpha",rule.id,date(2026,8,1),"maker",*TENANT)
        assert sum(line.debit for line in journal.lines)==sum(line.credit for line in journal.lines)==Decimal("1000.2500")
        assert journal.status=="generated"
    await engine.dispose()
