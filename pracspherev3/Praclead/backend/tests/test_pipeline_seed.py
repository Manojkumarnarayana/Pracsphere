"""Default sales pipeline seed. The Docker migrate job runs it with --if-empty on every deploy: a fresh database gets
the default pipeline (so the Sales Pipeline board is never blank), and an existing pipeline is never touched."""
from __future__ import annotations

import asyncio

from sqlalchemy import create_engine, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import NullPool

import app.main  # noqa: F401  (registers every model)
from app.db.base import Base
from app.sales.pipeline import bootstrap
from app.sales.pipeline.models import SalesPipeline, SalesPipelineStage


def _setup(tmp_path, monkeypatch):
    path = tmp_path / "seed.db"
    sync = create_engine(f"sqlite:///{path}")
    Base.metadata.create_all(sync)
    engine = create_async_engine(f"sqlite+aiosqlite:///{path}", poolclass=NullPool)
    monkeypatch.setattr(bootstrap, "AsyncSessionLocal", async_sessionmaker(engine, expire_on_commit=False))
    return sync


def test_if_empty_creates_the_default_pipeline(tmp_path, monkeypatch):
    sync = _setup(tmp_path, monkeypatch)
    assert asyncio.run(bootstrap.seed(if_empty=True)) == 0
    with Session(sync) as s:
        p = s.scalars(select(SalesPipeline)).one()
        assert p.code == "default-sales" and p.is_default
        stages = s.scalars(select(SalesPipelineStage).order_by(SalesPipelineStage.position)).all()
        assert [st.code for st in stages] == [x["code"] for x in bootstrap.STAGES]


def test_if_empty_leaves_an_existing_pipeline_alone(tmp_path, monkeypatch):
    sync = _setup(tmp_path, monkeypatch)
    asyncio.run(bootstrap.seed(if_empty=True))
    with Session(sync) as s:
        stage = s.scalars(select(SalesPipelineStage).where(SalesPipelineStage.code == "proposal")).one()
        stage.name, stage.probability = "Quote sent", 55
        s.commit()
    asyncio.run(bootstrap.seed(if_empty=True))
    with Session(sync) as s:
        stage = s.scalars(select(SalesPipelineStage).where(SalesPipelineStage.code == "proposal")).one()
        assert (stage.name, stage.probability) == ("Quote sent", 55)
        assert len(s.scalars(select(SalesPipeline)).all()) == 1
