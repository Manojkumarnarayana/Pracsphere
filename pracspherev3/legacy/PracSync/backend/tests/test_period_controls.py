import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db.base import Base
from app.services.controls_service import (PERIOD_MODULES, PeriodClosedError, ensure_period_open,
                                           period_control_status, set_all_period_modules, set_period_module)
from app.services.finance_foundation_service import resolve_company

SCHEMA_MAP={"core":None,"audit":None,"staging":None,"accounting":None,"close":None,"receivables":None,"payables":None,"procurement":None,"costing":None,"manufacturing":None,"banking":None,"treasury":None,"payroll":None,"reconciliation":None,"schedules":None,"assets":None,"consolidation":None,"analytics":None,"reporting":None,"direct_tax":None,"gst_compliance":None,"controls":None,"automation":None,"assistant":None,"sync_control":None,"integrations":None,"auth":None,"tally":None}
TENANT=("org-1","Test Organisation")


@pytest.mark.asyncio
async def test_close_all_reopen_individually_and_posting_guard():
    engine=create_async_engine("sqlite+aiosqlite:///:memory:",execution_options={"schema_translate_map":SCHEMA_MAP})
    async with engine.begin() as connection: await connection.run_sync(Base.metadata.create_all)
    sessions=async_sessionmaker(engine,expire_on_commit=False)
    async with sessions() as session:
        await resolve_company(session,"Alpha",*TENANT); await session.commit()
        initial=await period_control_status(session,"Alpha",*TENANT)
        assert initial["closed_count"]==0 and initial["open_count"]==len(PERIOD_MODULES)
        await ensure_period_open(session,"Alpha","sales")
        closed=await set_all_period_modules(session,"Alpha","close_all","controller",*TENANT)
        assert closed["closed_count"]==len(PERIOD_MODULES) and closed["open_count"]==0
        with pytest.raises(PeriodClosedError): await ensure_period_open(session,"Alpha","sales")
        with pytest.raises(PeriodClosedError): await ensure_period_open(session,"Alpha","journals")
        reopened=await set_period_module(session,"Alpha","sales","open","controller",*TENANT)
        assert reopened["open_count"]==1 and reopened["closed_count"]==len(PERIOD_MODULES)-1
        await ensure_period_open(session,"Alpha","sales")
        with pytest.raises(PeriodClosedError): await ensure_period_open(session,"Alpha","purchases")
        await ensure_period_open(session,"Unknown Co","sales")
        await ensure_period_open(session,None,"sales")
        with pytest.raises(LookupError): await set_period_module(session,"Alpha","not_a_module","open","controller",*TENANT)
        status=await period_control_status(session,"Alpha",*TENANT)
        sales=next(item for item in status["modules"] if item["module"]=="sales")
        assert sales["status"]=="open" and sales["changed_by"]=="controller" and sales["changed_at"] is not None
    await engine.dispose()
