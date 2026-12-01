from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db.base import Base
from app.models.finance import JournalProposal
from app.schemas.assets import AssetCreate, BookRunRequest, CapitalizeRequest, CwipCreate, DisposalCreate, TaxRunRequest, TransferCreate
from app.services.assets_service import capitalize_cwip, create_asset, create_cwip, dispose_asset, run_book_depreciation, run_tax_depreciation, transfer_asset

SCHEMA_MAP={"core":None,"audit":None,"staging":None,"accounting":None,"close":None,"receivables":None,"payables":None,"procurement":None,"costing":None,"manufacturing":None,"banking":None,"treasury":None,"payroll":None,"reconciliation":None,"schedules":None,"assets":None,"consolidation":None, "analytics": None, "reporting": None, "direct_tax": None, "gst_compliance": None, "controls": None, "automation": None, "assistant": None, "sync_control": None, "integrations": None, "auth": None, "tally": None, "auth": None, "tally": None}
TENANT=("org-1","Test Org")
async def db():
 engine=create_async_engine("sqlite+aiosqlite:///:memory:",execution_options={"schema_translate_map":SCHEMA_MAP})
 async with engine.begin() as conn:await conn.run_sync(Base.metadata.create_all)
 return engine,async_sessionmaker(engine,expire_on_commit=False)
def asset(code="A-1",capitalized=date(2026,4,1),gross="12000"):
 return AssetCreate(company="Alpha",asset_code=code,name=f"Asset {code}",category="Computers",acquisition_date=capitalized,capitalization_date=capitalized,gross_value=Decimal(gross),residual_value=0,useful_life_months=120,book_method="SLM",tax_block="Computers 40%",tax_wdv_rate=40,acquisition_voucher_reference="PUR-1",asset_ledger="Computers",depreciation_expense_ledger="Depreciation",accumulated_depreciation_ledger="Accumulated Depreciation")

@pytest.mark.asyncio
async def test_book_and_tax_depreciation_stay_separate():
 engine,factory=await db()
 async with factory() as session:
  first=await create_asset(session,asset(),"maker",*TENANT)
  second=await create_asset(session,asset("A-2",date(2026,11,1),"6000"),"maker",*TENANT)
  book_rows=await run_book_depreciation(session,BookRunRequest(company="Alpha",period_start=date(2026,4,1),period_end=date(2026,4,30)),"maker",*TENANT)
  assert len(book_rows)==1 and book_rows[0].journal_id
  journal=await session.scalar(select(JournalProposal).where(JournalProposal.id==book_rows[0].journal_id));await session.refresh(journal,attribute_names=["lines"])
  assert journal.source=="asset_depreciation" and journal.lines[0].ledger=="Depreciation"
  old_book=first.current_book_value
  tax_rows=await run_tax_depreciation(session,TaxRunRequest(company="Alpha",financial_year="2026-27"),"maker",*TENANT)
  assert len(tax_rows)==2 and next(row for row in tax_rows if row.asset_id==second.id).half_rate_applied is True
  assert all(row.status=="computed" for row in tax_rows)
  assert first.current_book_value==old_book  # tax never changes books
  assert first.current_tax_wdv!=first.gross_value
 await engine.dispose()

@pytest.mark.asyncio
async def test_cwip_capitalization_transfer_and_disposal_journal():
 engine,factory=await db()
 async with factory() as session:
  project=await create_cwip(session,CwipCreate(company="Alpha",project_code="CW-1",name="New plant",category="Plant",start_date=date(2025,6,1),accumulated_cost=100000),"maker",*TENANT)
  live=await capitalize_cwip(session,"Alpha",project.id,CapitalizeRequest(capitalization_date=date(2026,7,1),asset_code="PLANT-1",useful_life_months=180,tax_block="Plant 15%",tax_wdv_rate=15,asset_ledger="Plant",depreciation_expense_ledger="Depreciation",accumulated_depreciation_ledger="Accumulated Depreciation"),"maker",*TENANT)
  assert live.capitalization_date==date(2026,7,1) and live.acquisition_date==project.start_date
  transfer=await transfer_asset(session,TransferCreate(company="Alpha",asset_id=live.id,transfer_date=date(2026,8,1),to_cost_centre="Factory",to_location="Pune"),"maker",*TENANT)
  assert transfer.to_location=="Pune" and live.status=="transferred"
  disposal=await dispose_asset(session,DisposalCreate(company="Alpha",asset_id=live.id,disposal_date=date(2026,9,1),disposal_type="sale",proceeds=110000,proceeds_ledger="Bank",gain_loss_ledger="Gain or Loss on Sale"),"maker",*TENANT)
  journal=await session.scalar(select(JournalProposal).where(JournalProposal.id==disposal.journal_id));await session.refresh(journal,attribute_names=["lines"])
  assert disposal.gain_loss==Decimal("10000.0000") and sum(line.debit for line in journal.lines)==sum(line.credit for line in journal.lines)
  assert live.status=="disposed"
 await engine.dispose()
