"""HARD RULE 3: a payroll run is a checklist (calculate, approve, lock, pay). Only the allowed locks hold, each with a reason."""
from __future__ import annotations

import uuid
from datetime import date, timedelta

import pytest
from sqlalchemy import select

from app.database import SessionLocal
from app.models import FinancePosting, Loan, OneTimeItem, PayrollRun
from app.services import payroll as pr

from .world import build


@pytest.fixture()
def w(http, login, fake_auth):
    world = build(http, login, fake_auth)
    world.checker = login("admin", "checker@firm.test", "Chitra Checker")
    world.other = login("admin", "other@firm.test", "Om Other")
    return world


PAID = {"reference": "UTR-123456", "paid_on": date.today().isoformat()}


def _call(w, rid: str, step: str, h: dict | None = None, body: dict | None = None, code: int = 200) -> dict:  # noqa: ANN001
    r = w.http.post(f"/api/payroll/runs/{rid}/{step}", json=body, headers=h or w.admin)
    assert r.status_code == code, (step, r.status_code, r.text)
    return r.json()


def _new(w, calc: bool = True) -> dict:  # noqa: ANN001
    w.hire("E001", "Anil", lines={"BASIC": 30000, "SPECIAL": 10000}, link=False)
    run = w.post("/payroll/runs", {"pay_group_id": w.ids["group"], "month": "2026-04"})
    return _call(w, run["id"], "calculate") if calc else run


def _steps(run: dict) -> dict:
    return {s["key"]: s for s in run["checklist"]["steps"]}


def _get(w, rid: str, h: dict | None = None) -> dict:  # noqa: ANN001
    return w.http.get(f"/api/payroll/runs/{rid}", headers=h or w.admin).json()


def test_fresh_run_shows_checklist_with_reasons(w):
    run = _new(w, calc=False)
    st = _steps(run)
    assert run["checklist"]["progress"] == {"done": 0, "total": 4}
    assert not st["calculate"]["locked"]  # nothing is hidden or locked except with a reason
    assert "calculation results" in st["approve"]["lock_reason"]
    assert "approval" in st["lock"]["lock_reason"] and "approval" in st["pay"]["lock_reason"]


def test_approve_needs_calculation_results(w):
    run = _new(w, calc=False)
    r = _call(w, run["id"], "approve", w.checker, code=409)
    assert r["detail"]["code"] == "needs_calculation"


def test_maker_checker_preparer_cannot_approve_and_reason_is_shown(w):
    run = _new(w)
    assert "other than the preparer" in _steps(run)["approve"]["lock_reason"]  # shown to the preparer
    assert _call(w, run["id"], "approve", w.admin, code=403)["detail"]["code"] == "self_approval"
    other_view = _get(w, run["id"], w.checker)
    assert _steps(other_view)["approve"]["lock_reason"] == ""
    approved = _call(w, run["id"], "approve", w.checker)
    assert approved["status"] == "approved" and approved["approved_by"] == "Chitra Checker"
    assert approved["checklist"]["progress"]["done"] == 2


def test_lock_and_pay_need_the_approval_with_reasons(w):
    run = _new(w)
    assert _call(w, run["id"], "lock", code=409)["detail"]["code"] == "needs_approval"
    assert _call(w, run["id"], "mark-paid", body=PAID, code=409)["detail"]["code"] == "needs_approval"


def test_pay_needs_payment_evidence_but_not_the_lock(w):
    run = _new(w)
    _call(w, run["id"], "approve", w.checker)
    _call(w, run["id"], "mark-paid", body={"paid_on": PAID["paid_on"]}, code=422)  # no reference
    _call(w, run["id"], "mark-paid", body={**PAID, "reference": "x"}, code=422)  # too short
    _call(w, run["id"], "mark-paid", body={**PAID, "paid_on": (date.today() + timedelta(days=2)).isoformat()}, code=422)
    paid = _call(w, run["id"], "mark-paid", body=PAID)  # not locked: paying first is fine
    assert paid["status"] == "approved" and paid["checklist"]["progress"]["done"] == 3
    assert _steps(paid)["pay"]["detail"] == {"paid_on": PAID["paid_on"], "reference": "UTR-123456"}
    assert _call(w, run["id"], "mark-paid", body=PAID, code=409)["detail"]["code"] == "already_paid"
    locked = _call(w, run["id"], "lock")  # lock recorded after the payment, in any order
    assert locked["status"] == "paid" and locked["checklist"]["progress"] == {"done": 4, "total": 4}


def test_lock_before_pay_also_works_and_locked_is_immutable(w):
    run = _new(w)
    _call(w, run["id"], "approve", w.checker)
    locked = _call(w, run["id"], "lock")
    assert locked["status"] == "locked" and locked["finance_posting_status"] == "queued"
    assert _call(w, run["id"], "calculate", code=409)["detail"]["code"] == "run_locked"
    assert _call(w, run["id"], "lock", code=409)["detail"]["code"] == "run_locked"
    paid = _call(w, run["id"], "mark-paid", body=PAID)
    assert paid["status"] == "paid"


def test_recalculation_withdraws_approval_and_blocks_after_payment(w):
    run = _new(w)
    _call(w, run["id"], "approve", w.checker)
    again = _call(w, run["id"], "calculate")  # an approved but unlocked run can be recalculated
    assert again["status"] == "calculated" and not _steps(again)["approve"]["done"]
    assert any("approval was withdrawn" in x for x in again["warnings"])
    _call(w, run["id"], "approve", w.checker)
    _call(w, run["id"], "mark-paid", body=PAID)
    assert _call(w, run["id"], "calculate", code=409)["detail"]["code"] == "run_paid"


def test_hold_after_approval_withdraws_approval(w):
    run = _new(w)
    _call(w, run["id"], "approve", w.checker)
    item = run["items"][0]["id"]
    _call(w, run["id"], f"items/{item}/hold", body={"reason": "dispute"})
    assert _get(w, run["id"])["status"] == "calculated"


def test_bank_file_needs_approval(w):
    run = _new(w)
    r = w.http.get(f"/api/payroll/runs/{run['id']}/bank-file?reason=upload", headers=w.admin)
    assert r.status_code == 409
    _call(w, run["id"], "approve", w.checker)
    assert w.http.get(f"/api/payroll/runs/{run['id']}/bank-file?reason=upload", headers=w.admin).status_code == 200


def test_unlock_needs_different_user_and_reason_and_is_audited(w):
    run = _new(w)
    _call(w, run["id"], "approve", w.checker)
    _call(w, run["id"], "lock", w.admin)
    assert _get(w, run["id"], w.checker)["checklist"]["unlock"]["available"]
    assert "different user" in _get(w, run["id"], w.admin)["checklist"]["unlock"]["reason"]
    assert _call(w, run["id"], "unlock", w.admin, {"reason": "wrong attendance"}, code=403)["detail"]["code"] == "self_unlock"
    _call(w, run["id"], "unlock", w.other, {"reason": "ok"}, code=422)  # reason too short
    out = _call(w, run["id"], "unlock", w.other, {"reason": "wrong attendance"})
    assert out["status"] == "approved" and not _steps(out)["lock"]["done"]
    assert out["checklist"]["unlocks"][0]["reason"] == "wrong attendance" and out["checklist"]["unlocks"][0]["by"] == "Om Other"
    with SessionLocal() as db:
        from app.models import AuditLog

        rows = db.scalars(select(AuditLog).where(AuditLog.action == "payroll.unlock")).all()
        assert len(rows) == 1 and "wrong attendance" in rows[0].summary
        assert db.scalar(select(FinancePosting)).status == "cancelled"
    # unlocked run can be recalculated, re-approved and locked again; the journal is re-queued under the same key
    _call(w, run["id"], "calculate", w.other)
    _call(w, run["id"], "approve", w.checker)
    relocked = _call(w, run["id"], "lock", w.admin)
    assert relocked["status"] == "locked"
    with SessionLocal() as db:
        posts = db.scalars(select(FinancePosting)).all()
        assert len(posts) == 1 and posts[0].status == "queued"


def test_unlock_refused_when_paid_or_posted(w):
    run = _new(w)
    _call(w, run["id"], "approve", w.checker)
    _call(w, run["id"], "lock")
    _call(w, run["id"], "mark-paid", body=PAID)
    assert _call(w, run["id"], "unlock", w.other, {"reason": "mistake here"}, code=409)["detail"]["code"] == "cannot_unlock"
    run2 = w.post("/payroll/runs", {"pay_group_id": w.ids["group"], "month": "2026-05"})
    _call(w, run2["id"], "calculate")
    _call(w, run2["id"], "approve", w.checker)
    _call(w, run2["id"], "lock")
    with SessionLocal() as db:
        db.get(PayrollRun, uuid.UUID(run2["id"])).finance_posting_status = "posted"
        db.commit()
    assert _call(w, run2["id"], "unlock", w.other, {"reason": "mistake here"}, code=409)["detail"]["code"] == "cannot_unlock"


def test_unlock_releases_what_locking_consumed(w):
    e, _ = w.hire("E002", "Bina", lines={"BASIC": 30000}, link=False)
    w.post("/payroll/one-time", {"employee_id": e["id"], "month": "2026-04", "component_code": "BONUS", "kind": "earning", "amount": 1000})
    w.post("/loans", {"employee_id": e["id"], "kind": "advance", "principal": 5000, "emi": 5000, "start_month": "2026-04"})
    run = w.post("/payroll/runs", {"pay_group_id": w.ids["group"], "month": "2026-04"})
    _call(w, run["id"], "calculate")
    _call(w, run["id"], "approve", w.checker)
    _call(w, run["id"], "lock")
    with SessionLocal() as db:
        assert db.scalar(select(OneTimeItem)).run_item_id is not None
        assert db.scalar(select(Loan)).status == "closed"
    _call(w, run["id"], "unlock", w.other, {"reason": "re-check inputs"})
    with SessionLocal() as db:
        assert db.scalar(select(OneTimeItem)).run_item_id is None
        ln = db.scalar(select(Loan))
        assert ln.status == "active" and ln.recovered == 0


def test_status_is_derived_from_steps_and_triggers_still_guard(w):
    run = _new(w)
    with SessionLocal() as db:
        r = db.get(PayrollRun, uuid.UUID(run["id"]))
        assert pr.checklist(db, r)["progress"]["done"] == 1
        assert r.status == "calculated"
