"""Change lifecycle is a checklist (HARD RULE 3): any step in any order.

Only the allowed locks remain, each with its reason: evidence the step needs
(plans for authorization, planned window for scheduling, close code for
closing) and maker-checker (authorized / implementing / closed need an
approval from someone other than the preparer; standard changes excepted).
"""

from datetime import UTC, datetime

import pytest
from fastapi import HTTPException

from app.modules.devops.runtime.change_steps import (
    CHANGE_OUTCOMES,
    CHANGE_STEPS,
    build_change_transition_updates,
    build_clear_step_updates,
    change_steps,
    derive_state,
    legacy_steps,
    progress,
    static_lock_reasons,
)


NOW = datetime(2026, 8, 26, 12, 0, 0, tzinfo=UTC)

CHECKER = [{"approver_user_id": "checker", "decision": "approved"}]


def make_change(**overrides):
    change = {
        "number": "CHG0000001",
        "state": "draft",
        "change_type": "normal",
        "created_by": "preparer",
        "implementation_plan": "Deploy new build",
        "test_plan": "Smoke test",
        "rollback_plan": "Redeploy previous build",
        "planned_start": datetime(2026, 8, 27, 1, 0, 0, tzinfo=UTC),
        "planned_end": datetime(2026, 8, 27, 2, 0, 0, tzinfo=UTC),
    }

    change.update(overrides)

    return change


def record(change, step, **kwargs):
    kwargs.setdefault("approvals", CHECKER)
    updates = build_change_transition_updates(
        change, step, now=NOW, actor_id="preparer", **kwargs
    )
    return {**change, **updates}


# ---------------------------------------------------------------- order


@pytest.mark.parametrize("step", [*CHANGE_STEPS, *CHANGE_OUTCOMES])
def test_every_step_is_recordable_from_draft(step):
    change = make_change(change_type="standard")  # no maker-checker
    updates = build_change_transition_updates(
        change,
        step,
        now=NOW,
        actor_id="preparer",
        close_code="successful",
    )

    assert step in updates["steps"]
    assert updates["steps"][step]["by"] == "preparer"
    assert updates["state"] == step


def test_steps_record_out_of_order_and_state_is_furthest_step():
    change = make_change()
    for step in ("review", "scheduled", "implemented", "assessment"):
        change = record(change, step)

    assert set(change["steps"]) == {
        "review",
        "scheduled",
        "implemented",
        "assessment",
    }
    # A late "assessment" does not drag the state back.
    assert change["state"] == "review"
    assert change["scheduled_at"] == NOW
    assert change["actual_end"] == NOW


def test_standard_and_emergency_steps_are_not_path_restricted():
    # Steps outside a type's usual path can still be recorded.
    standard = record(make_change(change_type="standard"), "assessment")
    assert "assessment" in standard["steps"]

    emergency = record(make_change(change_type="emergency"), "scheduled")
    assert "scheduled" in emergency["steps"]


def test_terminal_states_can_be_reopened():
    closed = record(make_change(), "closed", close_code="successful")
    assert closed["state"] == "closed"

    cancelled = record(closed, "cancelled")
    assert cancelled["state"] == "cancelled"

    # Recording ordinary work resumes a cancelled change.
    resumed = record(cancelled, "implementing")
    assert "cancelled" not in resumed["steps"]
    assert resumed["cancelled_at"] is None
    assert resumed["state"] == "closed"  # the closed step is still recorded

    # Clearing a step un-records it and re-derives the state.
    cleared = {**resumed, **build_clear_step_updates(resumed, "closed", now=NOW)}
    assert "closed" not in cleared["steps"]
    assert cleared["closed_at"] is None
    assert cleared["state"] == "implementing"


def test_failed_then_back_to_review():
    change = record(make_change(), "implementing")
    change = record(change, "failed")
    assert change["state"] == "failed"
    assert change["actual_end"] == NOW

    change = record(change, "review")
    assert "failed" not in change["steps"]
    assert change["state"] == "review"


def test_unknown_step_is_rejected_as_vocabulary_not_order():
    with pytest.raises(HTTPException) as excinfo:
        build_change_transition_updates(make_change(), "bogus", now=NOW)

    assert excinfo.value.status_code == 422


def test_progress_counts_steps_of_the_types_path():
    change = record(make_change(change_type="standard"), "scheduled")
    assert progress(change) == {"done": 1, "total": 5}
    assert progress(make_change()) == {"done": 0, "total": 8}


def test_legacy_record_keeps_its_history():
    legacy = make_change(
        state="review",
        submitted_at=NOW,
        assessed_at=NOW,
        authorized_at=NOW,
        scheduled_at=NOW,
        actual_start=NOW,
        actual_end=NOW,
        updated_at=NOW,
    )
    steps = legacy_steps(legacy)
    assert set(steps) >= set(CHANGE_STEPS[:7])
    assert "closed" not in steps
    assert change_steps(legacy) == steps
    assert derive_state(steps) == "review"


# ---------------------------------------------------------------- locks


def test_authorization_requires_plans_for_normal_change():
    change = make_change(implementation_plan=None, rollback_plan=None)

    with pytest.raises(HTTPException) as excinfo:
        build_change_transition_updates(change, "authorization", now=NOW)

    assert excinfo.value.status_code == 409
    assert "implementation plan" in excinfo.value.detail
    assert "rollback plan" in excinfo.value.detail
    assert "authorization" in static_lock_reasons(change, [])


def test_authorization_plan_lock_skipped_for_emergency_and_standard():
    for change_type in ("emergency", "standard"):
        change = make_change(
            change_type=change_type,
            implementation_plan=None,
            test_plan=None,
            rollback_plan=None,
        )
        updates = build_change_transition_updates(
            change, "authorization", now=NOW
        )
        assert updates["state"] == "authorization"
        assert updates["assessed_at"] == NOW


def test_scheduling_requires_planned_window():
    change = make_change(planned_start=None, planned_end=None)

    with pytest.raises(HTTPException) as excinfo:
        record(change, "scheduled")

    assert excinfo.value.status_code == 409
    assert "Planned start and end" in excinfo.value.detail


def test_close_requires_close_code():
    change = make_change(change_type="standard")

    with pytest.raises(HTTPException) as excinfo:
        build_change_transition_updates(change, "closed", now=NOW)

    assert excinfo.value.status_code == 409
    assert "close code" in excinfo.value.detail

    updates = build_change_transition_updates(
        change,
        "closed",
        now=NOW,
        close_code="successful",
        close_notes="Deployed without incident",
        review_notes="PIR complete",
    )

    assert updates["state"] == "closed"
    assert updates["closed_at"] == NOW
    assert updates["close_code"] == "successful"
    assert updates["close_notes"] == "Deployed without incident"
    assert updates["review_notes"] == "PIR complete"


@pytest.mark.parametrize("step", ["authorized", "implementing", "closed"])
def test_maker_checker_refuses_preparer_and_missing_approval(step):
    change = make_change()
    kwargs = {"close_code": "successful"} if step == "closed" else {}

    # no approval at all
    with pytest.raises(HTTPException) as none_:
        build_change_transition_updates(
            change, step, now=NOW, approvals=[], **kwargs
        )
    assert none_.value.status_code == 409
    assert "someone other than the preparer" in none_.value.detail

    # the preparer approving their own change does not count
    own = [{"approver_user_id": "preparer", "decision": "approved"}]
    with pytest.raises(HTTPException) as self_:
        build_change_transition_updates(
            change, step, now=NOW, approvals=own, **kwargs
        )
    assert self_.value.status_code == 409

    # a rejection does not count either
    rejected = [{"approver_user_id": "checker", "decision": "rejected"}]
    with pytest.raises(HTTPException):
        build_change_transition_updates(
            change, step, now=NOW, approvals=rejected, **kwargs
        )

    # another approver unlocks it
    updates = build_change_transition_updates(
        change, step, now=NOW, approvals=CHECKER, **kwargs
    )
    assert step in updates["steps"]


def test_standard_change_is_excepted_from_maker_checker():
    change = make_change(change_type="standard")
    for step in ("authorized", "implementing"):
        updates = build_change_transition_updates(
            change, step, now=NOW, approvals=[]
        )
        assert step in updates["steps"]
    assert not {"authorized", "implementing", "closed"} & set(
        static_lock_reasons(change, [])
    )


def test_only_evidence_and_maker_checker_locks_exist():
    locks = static_lock_reasons(make_change(), [])
    assert set(locks) == {"authorized", "implementing", "closed"}
    locks = static_lock_reasons(
        make_change(implementation_plan=None, planned_start=None), CHECKER
    )
    assert set(locks) == {"authorization", "scheduled"}


def test_system_writers_bypass_locks_with_enforce_false():
    updates = build_change_transition_updates(
        make_change(),
        "implementing",
        now=NOW,
        actor_id="system",
        enforce_locks=False,
    )
    assert updates["actual_start"] == NOW
    assert updates["state"] == "implementing"
