from datetime import date
from decimal import Decimal
import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker,create_async_engine
from app.db.base import Base
from app.schemas.costing import LandedCostCreate,MovementCreate
from app.services.costing_service import costing_service,financial_year
SCHEMA_MAP={"core":None,"audit":None,"staging":None,"accounting":None,"close":None,"receivables":None,"payables":None,"procurement":None,"costing":None,"manufacturing":None,"banking":None,"treasury":None, "payroll": None, "reconciliation": None, "schedules": None, "assets": None, "consolidation": None, "analytics": None, "reporting": None, "direct_tax": None, "gst_compliance": None, "controls": None, "automation": None, "assistant": None, "sync_control": None, "integrations": None, "auth": None, "tally": None, "schedules": None, "assets": None, "consolidation": None, "assets": None, "consolidation": None, "consolidation": None}
async def movement(session,company,item,day,direction,qty,cost,lot=None,serial=None,ref=None):
 return await costing_service.add_movement(session,MovementCreate(company=company.name,stock_item=item,movement_date=day,direction=direction,quantity=Decimal(str(qty)),unit_cost=Decimal(str(cost)),lot_number=lot,serial_number=serial,voucher_number=ref),company,"user-1")
@pytest.mark.asyncio
async def test_costing_methods_layers_landed_cost_and_method_lock():
 engine=create_async_engine("sqlite+aiosqlite:///:memory:",execution_options={"schema_translate_map":SCHEMA_MAP})
 async with engine.begin() as connection:await connection.run_sync(Base.metadata.create_all)
 factory=async_sessionmaker(engine,expire_on_commit=False)
 async with factory() as session:
  company=await costing_service.company(session,"Alpha Ltd","org-1","Test Org")
  for item in ["FIFO Item","LIFO Item","Average Item"]:
   await movement(session,company,item,date(2026,1,1),"inward",10,10,ref=f"{item}-P1");await movement(session,company,item,date(2026,2,1),"inward",10,20,ref=f"{item}-P2");await movement(session,company,item,date(2026,3,1),"outward",12,0,ref=f"{item}-S1")
  fifo=(await costing_service.value(session,company,"fifo","FIFO Item"))["items"][0]
  lifo=(await costing_service.value(session,company,"lifo","LIFO Item"))["items"][0]
  average=(await costing_service.value(session,company,"weighted-average","Average Item"))["items"][0]
  assert fifo["quantity"]==8 and fifo["value"]==160
  assert lifo["quantity"]==8 and lifo["value"]==80
  assert average["quantity"]==8 and average["value"]==120
  await movement(session,company,"Specific Item",date(2026,1,1),"inward",5,10,lot="A",ref="SP-P1");await movement(session,company,"Specific Item",date(2026,1,2),"inward",5,20,lot="B",ref="SP-P2");await movement(session,company,"Specific Item",date(2026,2,1),"outward",4,0,lot="B",ref="SP-S1")
  specific=(await costing_service.value(session,company,"specific","Specific Item"))["items"][0]
  assert specific["quantity"]==6 and specific["value"]==70
  await movement(session,company,"Landed Item",date(2026,1,1),"inward",10,10,ref="PUR-1")
  await costing_service.allocate_landed(session,LandedCostCreate(company="Alpha Ltd",purchase_reference="PUR-1",allocation_basis="value",freight=20,line_items=[{"stock_item":"Landed Item","quantity":10,"value":100}]),company)
  landed=(await costing_service.value(session,company,"fifo","Landed Item"))["items"][0]
  assert landed["value"]==120
  with pytest.raises(ValueError,match="locked to fifo"):await costing_service.lock_method(session,company,"Landed Item","lifo",financial_year(date.today()))
 await engine.dispose()
