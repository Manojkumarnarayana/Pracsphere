"""Seed area global_round3 (Starred part): stars on every Starred tab kind, one archived star, stable ids."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from tests.test_seed_demo_data import ME, make_ctx, seed  # noqa: F401 - module fixture


def _rows(plan, table):
    return [v for m, rows in plan.groups if m.__tablename__ == table for _rid, v in rows]


def test_round3_starred_rows(seed):  # noqa: F811 - pytest fixture
    now = datetime(2026, 10, 22, 6, 30, tzinfo=UTC)
    plan = seed.build_plan(make_ctx(seed, focus=True, now=now), office_ws=None)
    ids = plan.ids()
    stars = {v["record_type"]: v for v in _rows(plan, "global_starred_records")}
    for record_type in ("office.client", "office.document_record", "office.approval_request", "office.recurring_definition",
                        "personal.note", "personal.goal", "personal.reminder", "office.meeting", "personal.bookmark",
                        "personal.contact"):
        assert record_type in stars, record_type
    # every new star points at a row the plan seeds (records live in other areas or in this module)
    r3 = [v for rid, v in ((rid, v) for m, rows in plan.groups if m.__tablename__ == "global_starred_records" for rid, v in rows)
          if v.get("tags") and v["record_type"] not in ("office.project", "office.job", "office.service_ticket", "office.task")]
    assert r3 and all(v["record_id"] in ids for v in r3)
    archive = _rows(plan, "global_starred_archive")
    assert len(archive) == 1 and archive[0]["star_id"] in ids and archive[0]["user_id"] == ME
    assert {v["url"] for v in _rows(plan, "personal_bookmarks")} >= {"https://www.mca.gov.in", "https://www.gst.gov.in"}


def test_round3_starred_ids_are_stable(seed):  # noqa: F811
    now = datetime(2026, 10, 22, 6, 30, tzinfo=UTC)
    a = seed.build_plan(make_ctx(seed, focus=True, now=now), office_ws=None, areas=("global_round3",))
    b = seed.build_plan(make_ctx(seed, focus=False, now=now + timedelta(days=4)), office_ws=None, areas=("global_round3",))
    assert a.ids() == b.ids()
