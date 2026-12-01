import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db.base import Base
from app.services import sync_service as module

SCHEMA_MAP = {"core": None, "audit": None, "staging": None, "accounting": None, "close": None, "receivables": None, "payables": None, "procurement": None, "costing": None, "manufacturing": None, "banking": None, "treasury": None, "payroll": None, "reconciliation": None, "schedules": None, "assets": None, "consolidation": None, "analytics": None, "reporting": None, "direct_tax": None, "gst_compliance": None, "controls": None, "automation": None, "assistant": None, "sync_control": None, "integrations": None, "auth": None, "tally": None}


@pytest.mark.asyncio
async def test_sync_history_and_errors_round_trip(monkeypatch):
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", execution_options={"schema_translate_map": SCHEMA_MAP})
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    monkeypatch.setattr(module, "SessionLocal", sessions)
    service = module.SyncService()

    await service._append_history({"id": "run-1", "company": "Alpha", "status": "success", "started_at": "2026-08-21T10:00:00+00:00"})
    failed = {"id": "run-2", "company": "Alpha", "status": "failed", "started_at": "2026-08-21T11:00:00+00:00", "message": "boom"}
    await service._append_error(failed)
    await service._append_history(failed)
    await service._append_history({"id": "run-3", "company": "Beta", "status": "success", "started_at": "2026-08-21T12:00:00+00:00"})

    history = await service.history(company="Alpha", limit=10)
    assert [row["id"] for row in history] == ["run-2", "run-1"]
    assert [row["id"] for row in await service.history(company=None, limit=10)] == ["run-3", "run-2", "run-1"]

    errors = await service.errors(company="Alpha", limit=10)
    assert len(errors) == 1 and errors[0]["message"] == "boom"
    assert await service.error_count(company="Alpha") == 1
    assert await service.error_count(company="Beta") == 0

    await engine.dispose()
