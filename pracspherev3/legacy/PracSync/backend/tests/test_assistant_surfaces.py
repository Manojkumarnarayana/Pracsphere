from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db.base import Base
from app.models.controls import ControlRule, ControlViolation
from app.models.reconciliation import ReconciliationItem
from app.schemas.assistant_surfaces import DraftReviewCreate, InvestigationRequest
from app.services import assistant_surfaces_service as service
from app.services.assistant_cache import CacheEntry
from app.services.finance_foundation_service import resolve_company


SCHEMA_MAP = {
    "core": None, "audit": None, "staging": None, "accounting": None, "close": None,
    "receivables": None, "payables": None, "procurement": None, "costing": None,
    "manufacturing": None, "banking": None, "treasury": None, "payroll": None,
    "reconciliation": None, "schedules": None, "assets": None, "consolidation": None,
    "analytics": None, "reporting": None, "direct_tax": None, "gst_compliance": None,
    "controls": None, "automation": None, "assistant": None, "sync_control": None, "integrations": None, "auth": None, "tally": None,
}


@pytest.mark.asyncio
async def test_assistant_action_queue_accept_reject_and_review(monkeypatch):
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:", execution_options={"schema_translate_map": SCHEMA_MAP}
    )
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    async with sessions() as session:
        company = await resolve_company(session, "Alpha", "org-1", "Test Organisation")
        entry = CacheEntry(
            kind="pending_action",
            payload={"tool": "create_journal", "args": {"reference": "AI-1"}, "company": "Alpha"},
            expires_at=999999999,
        )
        proposal = await service.persist_chat_action(
            session, company, "token-1", entry, "Draft journal AI-1", "assistant-user"
        )

        async def fake_execute(tool, args, company_name):
            return {"tool": tool, "reference": args["reference"], "company": company_name}

        monkeypatch.setattr(service, "execute_write", fake_execute)
        accepted = await service.accept(session, company, proposal, "controller")
        assert accepted.status == "executed"
        assert accepted.execution_result["reference"] == "AI-1"

        draft = await service.create_draft(
            session,
            company,
            DraftReviewCreate(
                company="Alpha",
                kind="reconciliation_note",
                title="Explain variance",
                summary="Draft note for the control account.",
                content={"note": "Timing difference"},
            ),
            "assistant-user",
        )
        assert [row.id for row in await service.list_actions(session, company, review_only=True)] == [draft.id]
        rejected = await service.reject(session, draft, "controller", "Needs source evidence")
        assert rejected.status == "rejected" and rejected.error == "Needs source evidence"
    await engine.dispose()


@pytest.mark.asyncio
async def test_insights_and_guided_reconciliation_investigation(monkeypatch):
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:", execution_options={"schema_translate_map": SCHEMA_MAP}
    )
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    async with sessions() as session:
        company = await resolve_company(session, "Alpha", "org-1", "Test Organisation")
        rule = ControlRule(
            organisation_id=company.organisation_id,
            company_id=company.id,
            name="Large journal",
            rule_type="journal_amount_approval",
            severity="critical",
        )
        session.add(rule)
        await session.flush()
        session.add(ControlViolation(
            organisation_id=company.organisation_id,
            company_id=company.id,
            rule_id=rule.id,
            fingerprint="fingerprint-1",
            title="Journal exceeded threshold",
            severity="critical",
            source_type="journal",
            source_id="JV-1",
            status="open",
        ))
        item = ReconciliationItem(
            organisation_id=company.organisation_id,
            company_id=company.id,
            reconciliation_type="customers",
            control_account="Sundry Debtors",
            period_start=date(2026, 7, 1),
            period_end=date(2026, 7, 31),
            expected_balance=Decimal("1000"),
            book_balance=Decimal("900"),
            variance=Decimal("100"),
            status="mismatch",
        )
        session.add(item)
        await session.commit()

        async def fake_receivables(company_name, as_of):
            return {"total_receivable": 1000, "age_totals": {"61-90": 200, "90+": 100}}

        monkeypatch.setattr(service.receivables_service, "get_receivables", fake_receivables)
        report = await service.insights(session, company)
        assert {row["id"] for row in report["findings"]} == {
            "receivables-over-60", "open-reconciliations", "open-controls"
        }
        investigation = await service.investigate(
            session,
            company,
            InvestigationRequest(
                company="Alpha", source="reconciliation_variance", reference_id=item.id
            ),
        )
        assert investigation["contributors"]["variance"] == Decimal("100")
        assert len(investigation["steps"]) == 3
    await engine.dispose()
