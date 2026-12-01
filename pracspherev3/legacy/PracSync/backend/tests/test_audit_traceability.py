from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.auth import AuthenticatedUser, FinanceAccess, FinanceMembership
from app.db.base import Base
from app.models.finance import AuditEvent, JournalLine, JournalProposal
from app.schemas.audit import AccessReviewCreate
from app.schemas.payables import VendorCreate, VendorUpdate
from app.services.audit_service import EVIDENCE_DIR, data_lineage, evidence_file, save_evidence, sign_access_review, versions
from app.services.finance_foundation_service import resolve_company
from app.services.payables_operations_service import payables_operations_service

SCHEMA_MAP={"core":None,"audit":None,"staging":None,"accounting":None,"close":None,"receivables":None,"payables":None,"procurement":None,"costing":None,"manufacturing":None,"banking":None,"treasury":None,"payroll":None,"reconciliation":None,"schedules":None,"assets":None,"consolidation":None,"analytics":None,"reporting":None,"direct_tax":None,"gst_compliance":None,"controls":None,"automation":None,"assistant":None,"sync_control":None,"integrations":None,"auth":None,"tally":None,"auth":None,"tally":None}
TENANT=("org-1","Test Organisation")


@pytest.mark.asyncio
async def test_shared_hook_enriches_domain_events_without_duplicates_and_reconstructs_versions():
 engine=create_async_engine("sqlite+aiosqlite:///:memory:",execution_options={"schema_translate_map":SCHEMA_MAP})
 async with engine.begin() as connection:await connection.run_sync(Base.metadata.create_all)
 sessions=async_sessionmaker(engine,expire_on_commit=False)
 async with sessions() as session:
  co=await resolve_company(session,"Alpha",*TENANT)
  vendor=await payables_operations_service.create_vendor(session,VendorCreate(company="Alpha",name="Vendor",bank_account_number="12345678"),co,"maker")
  await payables_operations_service.update_vendor(session,vendor,VendorUpdate(bank_account_number="87654321"),co,"editor")
  rows=list((await session.scalars(select(AuditEvent).where(AuditEvent.entity_id==vendor.id).order_by(AuditEvent.occurred_at))).all())
  assert len(rows)==2 and [row.action for row in rows]==["created","updated"],[(r.action,r.entity_type,r.before,r.after,r.details) for r in rows]
  assert rows[1].before["bank_account_number"]=="***5678" and rows[1].after["bank_account_number"]=="***4321"
  assert rows[1].details["bank_details_changed"] is True
  history=await versions(session,"Alpha",*TENANT,"vendor",vendor.id)
  assert len(history)==2 and history[-1]["state"]["bank_account_number"]=="***4321"
 await engine.dispose()


@pytest.mark.asyncio
async def test_evidence_lineage_and_access_review():
 engine=create_async_engine("sqlite+aiosqlite:///:memory:",execution_options={"schema_translate_map":SCHEMA_MAP})
 async with engine.begin() as connection:await connection.run_sync(Base.metadata.create_all)
 sessions=async_sessionmaker(engine,expire_on_commit=False);stored=None
 try:
  async with sessions() as session:
   co=await resolve_company(session,"Alpha",*TENANT)
   journal=JournalProposal(organisation_id=co.organisation_id,company_id=co.id,journal_date=date(2026,8,1),source="manual",reference="JV-1",status="posted",created_by="maker",updated_by="maker")
   journal.lines=[JournalLine(line_number=1,ledger="Rent",debit=Decimal("1000"),credit=0),JournalLine(line_number=2,ledger="Bank",debit=0,credit=Decimal("1000"))]
   session.add(journal);await session.commit()
   lineage=await data_lineage(session,"Alpha",*TENANT,"Rent",date(2026,4,1),date(2027,3,31))
   assert len(lineage["postings"])==1 and lineage["debit"]==Decimal("1000.0000") and lineage["postings"][0]["audit_events"]
   evidence=await save_evidence(session,co,"journal_proposal",journal.id,"Invoice","invoice.pdf","application/pdf",b"%PDF-test","support","maker");stored=evidence.stored_filename
   row,path=await evidence_file(session,"Alpha",evidence.id,*TENANT);assert row.sha256 and path.read_bytes()==b"%PDF-test"
   access=FinanceAccess(user=AuthenticatedUser(id="u-1",username="owner"),membership=FinanceMembership(organisation_id=TENANT[0],organisation_name=TENANT[1],role="owner",permissions=["*"],companies=["Alpha"]))
   review=await sign_access_review(session,AccessReviewCreate(company="Alpha",review_period="2026-Q3",decision="appropriate"),access)
   assert review.permissions==["*"] and review.reviewer_id=="u-1"
 finally:
  if stored:(EVIDENCE_DIR/stored).unlink(missing_ok=True)
  await engine.dispose()
