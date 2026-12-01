from unittest.mock import AsyncMock

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker,create_async_engine

from app.db.base import Base
from app.schemas.automation_workflows import WorkflowCreate,WorkflowUpdate
from app.services import automation_workflow_service as service

SCHEMA_MAP={"core":None,"audit":None,"staging":None,"accounting":None,"close":None,"receivables":None,"payables":None,"procurement":None,"costing":None,"manufacturing":None,"banking":None,"treasury":None,"payroll":None,"reconciliation":None,"schedules":None,"assets":None,"consolidation":None,"analytics":None,"reporting":None,"direct_tax":None,"gst_compliance":None,"controls":None,"automation":None,"assistant":None,"sync_control":None,"integrations":None,"auth":None,"tally":None,"auth":None,"tally":None}
TENANT=("org-1","Test Organisation")


@pytest.mark.asyncio
async def test_versioned_workflow_runs_ordered_steps_and_records_parent_run(monkeypatch):
 engine=create_async_engine("sqlite+aiosqlite:///:memory:",execution_options={"schema_translate_map":SCHEMA_MAP})
 async with engine.begin() as connection:await connection.run_sync(Base.metadata.create_all)
 sessions=async_sessionmaker(engine,expire_on_commit=False)
 child=AsyncMock(side_effect=[{"id":"run-1","status":"success","sync_run":{"masters_synced":4}},{"id":"run-2","status":"success","sync_run":{"transactions_synced":7}}]);record=AsyncMock(side_effect=lambda run:run)
 monkeypatch.setattr(service.automation_service,"run_job",child);monkeypatch.setattr(service.automation_service,"record_run",record)
 async with sessions() as session:
  workflow=await service.create_workflow(session,WorkflowCreate(company="Alpha",name="Nightly close sync",trigger_type="manual",conditions=[{"field":"period_closed","operator":"equals","value":"true"}],steps=[{"name":"Masters first","job_type":"masters_sync"},{"name":"Transactions second","job_type":"transactions_sync"}]),"maker",*TENANT)
  with pytest.raises(ValueError,match="published"):await service.run_workflow(session,"Alpha",workflow.id,{"period_closed":"true"},"maker",*TENANT)
  workflow=await service.update_workflow(session,"Alpha",workflow.id,WorkflowUpdate(status="published"),"maker",*TENANT)
  result=await service.run_workflow(session,"Alpha",workflow.id,{"period_closed":"true"},"runner",*TENANT)
  assert workflow.version==2 and result["status"]=="success" and result["records_affected"]==11
  assert [step["job_type"] for step in result["workflow_steps"]]==["masters_sync","transactions_sync"]
  assert child.await_count==2 and record.await_count==1
  skipped=await service.run_workflow(session,"Alpha",workflow.id,{"period_closed":"false"},"runner",*TENANT)
  assert skipped["status"]=="skipped" and child.await_count==2
 await engine.dispose()


def test_scheduled_workflow_requires_schedule():
 with pytest.raises(ValueError,match="schedule expression"):WorkflowCreate(company="Alpha",name="Bad schedule",trigger_type="scheduled",steps=[{"name":"Sync","job_type":"full_sync"}])
