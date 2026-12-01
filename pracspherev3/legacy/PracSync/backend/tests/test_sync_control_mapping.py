from datetime import date

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db.base import Base
from app.schemas.sync_mappings import MappingCreate, QueueCreate
from app.services import sync_mappings_service as service
from app.services.finance_foundation_service import resolve_company
from app.services.sync_service import sync_service


SCHEMA_MAP = {
    "core": None, "audit": None, "staging": None, "accounting": None, "close": None,
    "receivables": None, "payables": None, "procurement": None, "costing": None,
    "manufacturing": None, "banking": None, "treasury": None, "payroll": None,
    "reconciliation": None, "schedules": None, "assets": None, "consolidation": None,
    "analytics": None, "reporting": None, "direct_tax": None, "gst_compliance": None,
    "controls": None, "automation": None, "assistant": None, "sync_control": None, "integrations": None, "auth": None, "tally": None,
}


@pytest.mark.asyncio
async def test_mapping_unmapped_and_durable_queue_processing(monkeypatch):
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:", execution_options={"schema_translate_map": SCHEMA_MAP}
    )
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    async with sessions() as session:
        company = await resolve_company(session, "Alpha", "org-1", "Test Organisation")

        async def synced_datasets(*, company):
            return {"ledgers": [
                {"name": "Sales", "guid": "g-1"},
                {"name": "Purchases", "guid": "g-2"},
            ]}

        monkeypatch.setattr(service.sync_service, "synced_datasets", synced_datasets)
        await service.save_mapping(session, company, MappingCreate(
            company="Alpha", entity_type="ledgers", tally_identifier="guid:g-1",
            tally_name="Sales", pracsync_entity_id="ledger-1", pracsync_entity_name="Sales",
        ), "mapper")
        missing = await service.unmapped(session, company, "ledgers")
        assert [row["name"] for row in missing] == ["Purchases"]

        queue = await service.create_queue_item(session, company, QueueCreate(
            company="Alpha", direction="pull", scopes=["ledgers"],
            from_date=date(2026, 4, 1), to_date=date(2027, 3, 31),
        ), "operator")

        async def run_scoped_sync(**kwargs):
            assert kwargs["direction"] == "pull" and kwargs["scopes"] == ["ledgers"]
            return {"id": "run-1", "status": "success", "changed_records": 1}

        monkeypatch.setattr(service.sync_service, "run_scoped_sync", run_scoped_sync)
        processed = await service.process_queue_item(session, company, queue, "operator")
        assert processed.status == "completed" and processed.result["id"] == "run-1"
    await engine.dispose()


@pytest.mark.asyncio
async def test_scoped_pull_and_mapping_gated_push(monkeypatch):
    import app.services.sync_service as sync_module

    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:", execution_options={"schema_translate_map": SCHEMA_MAP}
    )
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    monkeypatch.setattr(sync_module, "SessionLocal", async_sessionmaker(engine, expire_on_commit=False))

    stored: dict[str, list] = {}

    async def fake_load_datasets(company):
        return dict(stored)

    async def fake_replace_datasets(*, company, datasets, from_date=None, to_date=None):
        stored.update(datasets)

    monkeypatch.setattr(sync_module.tally_store, "load_datasets", fake_load_datasets)
    monkeypatch.setattr(sync_module.tally_store, "replace_datasets", fake_replace_datasets)
    requests = []

    async def fake_post(xml, *, live=False):
        requests.append(xml)
        if xml == "<PUSH />":
            return "<RESPONSE><CREATED>1</CREATED></RESPONSE>"
        return "<ENVELOPE><LEDGER NAME='Sales'><GUID>g-1</GUID></LEDGER></ENVELOPE>"

    monkeypatch.setattr(sync_module.tally_client, "post_xml", fake_post)
    pull = await sync_service.run_scoped_sync(
        company="Alpha", direction="pull", scopes=["ledgers"],
        from_date=date(2026, 4, 1), to_date=date(2027, 3, 31),
    )
    assert pull["direction"] == "pull" and pull["scopes"] == ["ledgers"]
    # The ledgers scope now also pulls cost centres into the local database.
    assert len(requests) == 2 and "Ledger" in requests[0] and "CostCentre" in requests[1]
    push = await sync_service.run_scoped_sync(
        company="Alpha", direction="push", scopes=["ledgers"],
        from_date=date(2026, 4, 1), to_date=date(2027, 3, 31),
        mappings=[{"entity_type": "ledgers", "metadata": {"push_xml": "<PUSH />"}}],
    )
    assert push["records_pushed"] == 1 and requests[-1] == "<PUSH />"
    await engine.dispose()
