from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker,create_async_engine

from app.db.base import Base
from app.schemas.hrms import AttendanceUpsert,LeaveLedgerCreate,LeaveRequestCreate,LeaveTypeCreate
from app.schemas.payroll import EmployeeCreate,PayrollRunCreate,SalaryStructureCreate
from app.services.hrms_service import hrms_service
from app.services.payroll_service import payroll_service

SCHEMA_MAP={"core":None,"audit":None,"staging":None,"accounting":None,"close":None,"receivables":None,"payables":None,"procurement":None,"costing":None,"manufacturing":None,"banking":None,"treasury":None,"payroll":None, "reconciliation": None, "schedules": None, "assets": None, "consolidation": None, "analytics": None, "reporting": None, "direct_tax": None, "gst_compliance": None, "controls": None, "automation": None, "assistant": None, "sync_control": None, "integrations": None, "auth": None, "tally": None, "schedules": None, "assets": None, "consolidation": None, "assets": None, "consolidation": None, "consolidation": None}

@pytest.mark.asyncio
async def test_unified_lop_deduplicates_attendance_and_leave_and_feeds_payroll():
 engine=create_async_engine("sqlite+aiosqlite:///:memory:",execution_options={"schema_translate_map":SCHEMA_MAP})
 async with engine.begin() as connection:await connection.run_sync(Base.metadata.create_all)
 factory=async_sessionmaker(engine,expire_on_commit=False)
 async with factory() as session:
  company=await payroll_service.company(session,"Alpha Ltd","org-1","Test Org")
  employee=await payroll_service.create_employee(session,EmployeeCreate(company="Alpha Ltd",employee_code="EMP-HR",name="HRMS Employee",joining_date=date(2025,1,1),pf_enabled=True,esi_enabled=False),company,"user-1")
  await payroll_service.create_structure(session,SalaryStructureCreate(company="Alpha Ltd",employee_id=employee.id,effective_from=date(2025,4,1),basic=Decimal("31000")),company,"user-1")
  paid=await hrms_service.create_leave_type(session,company,LeaveTypeCreate(company="Alpha Ltd",code="CL",name="Casual leave",is_paid=True,annual_entitlement=12),"user-1")
  unpaid=await hrms_service.create_leave_type(session,company,LeaveTypeCreate(company="Alpha Ltd",code="LOP",name="Unpaid leave",is_paid=False),"user-1")
  await hrms_service.create_ledger(session,company,LeaveLedgerCreate(company="Alpha Ltd",employee_id=employee.id,leave_type_id=paid.id,entry_date=date(2026,1,1),quantity=5,entry_type="opening"),"user-1")
  for day in [10,12,13]:await hrms_service.upsert_attendance(session,company,AttendanceUpsert(company="Alpha Ltd",employee_id=employee.id,attendance_date=date(2026,1,day),status="absent"),"user-1")
  unpaid_request=await hrms_service.request_leave(session,company,LeaveRequestCreate(company="Alpha Ltd",employee_id=employee.id,leave_type_id=unpaid.id,from_date=date(2026,1,10),to_date=date(2026,1,11)),"user-1")
  await hrms_service.review_leave(session,company,unpaid_request,"approved","manager-1")
  paid_request=await hrms_service.request_leave(session,company,LeaveRequestCreate(company="Alpha Ltd",employee_id=employee.id,leave_type_id=paid.id,from_date=date(2026,1,12),to_date=date(2026,1,12)),"user-1")
  await hrms_service.review_leave(session,company,paid_request,"approved","manager-1")
  half_paid=await hrms_service.request_leave(session,company,LeaveRequestCreate(company="Alpha Ltd",employee_id=employee.id,leave_type_id=paid.id,from_date=date(2026,1,13),to_date=date(2026,1,13),days=Decimal("0.5")),"user-1")
  await hrms_service.review_leave(session,company,half_paid,"approved","manager-1")
  summary=await hrms_service.lop_breakdown(session,company,employee.id,date(2026,1,1),date(2026,1,31))
  assert summary["lop_days"]==2.5
  assert summary["paid_leave_days"]==1.5
  assert await hrms_service.balance(session,company,employee.id,paid.id)==Decimal("3.50")
  run=await payroll_service.create_run(session,PayrollRunCreate(company="Alpha Ltd",period_start=date(2026,1,1),period_end=date(2026,1,31),pay_date=date(2026,2,1)),company,"user-1")
  [line]=await payroll_service.lines(session,company,run.id)
  assert line.gross_earnings==Decimal("28500.0000")
  assert line.deductions["lop_days"]==2.5
  assert line.deductions["lop_deduction"]==2500.0
 await engine.dispose()
