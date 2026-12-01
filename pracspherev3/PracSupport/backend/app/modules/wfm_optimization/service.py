from collections import defaultdict
from datetime import UTC, datetime

from app.db.base import is_object_id
from fastapi import HTTPException

from app.modules.devops.service import serialize
from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.wfm_optimization import wfm_leave_requests, wfm_optimizer_runs, wfm_schedule_recommendations, wfm_shift_swap_requests, wfm_shifts, wfm_staffing_requirements
from app.db.compat import conds, order
from app.db.tables.agent_routing import agent_profiles


def _parse(value: str):
    parsed = datetime.fromisoformat(
        value.replace(
            "Z",
            "+00:00",
        )
    )

    if parsed.tzinfo is None:
        parsed = parsed.replace(
            tzinfo=UTC
        )

    return parsed.astimezone(
        UTC
    )


async def optimize_schedule(payload, actor_id: str):
    pg = await current_pg()
    date_from = _parse(
        payload.date_from
    )

    date_to = _parse(
        payload.date_to
    )

    if date_to <= date_from:
        raise HTTPException(
            status_code=400,
            detail="date_to must be after date_from",
        )

    requirements = await q.find(pg, wfm_staffing_requirements, wfm_staffing_requirements.c.queue_key == payload.queue_key, wfm_staffing_requirements.c.date >= date_from.date().isoformat(), wfm_staffing_requirements.c.date <= date_to.date().isoformat(), order_by=wfm_staffing_requirements.c.date.asc().nulls_first(), limit=1000)

    profiles = await q.find(pg, agent_profiles, *conds(agent_profiles, {
            "active":
                True,
        }), order_by=order(agent_profiles, [("user_id", 1)]), limit=10000)

    leave_rows = await q.find(pg, wfm_leave_requests, wfm_leave_requests.c.state == "approved", wfm_leave_requests.c.starts_at <= date_to, wfm_leave_requests.c.ends_at >= date_from, limit=10000)

    leave_by_user = defaultdict(
        list
    )

    for leave in leave_rows:
        leave_by_user[
            leave[
                "user_id"
            ]
        ].append(
            (
                leave[
                    "starts_at"
                ],
                leave[
                    "ends_at"
                ],
            )
        )

    assigned_hours = defaultdict(
        float
    )

    recommendations = []

    for requirement in requirements:
        day = datetime.fromisoformat(
            requirement[
                "date"
            ]
            +
            "T09:00:00+00:00"
        )

        required = int(
            requirement.get(
                "required_agents",
                1,
            )
        )

        eligible = []

        for profile in profiles:
            user_id = profile[
                "user_id"
            ]

            if assigned_hours[
                user_id
            ] + 9 > payload.max_weekly_hours:
                continue

            unavailable = False

            for start, end in leave_by_user.get(
                user_id,
                [],
            ):
                if (
                    start
                    <=
                    day
                    <=
                    end
                ):
                    unavailable = True
                    break

            if unavailable:
                continue

            eligible.append(
                (
                    assigned_hours[
                        user_id
                    ],
                    user_id,
                )
            )

        eligible.sort(
            key=lambda item: (
                item[
                    0
                ],
                item[
                    1
                ],
            )
        )

        selected = eligible[
            :required
        ]

        for _, user_id in selected:
            assigned_hours[
                user_id
            ] += min(
                9.0,
                payload.max_daily_hours,
            )

            recommendations.append(
                {
                    "queue_key":
                        payload.queue_key,
                    "date":
                        requirement[
                            "date"
                        ],
                    "user_id":
                        user_id,
                    "recommended_hours":
                        min(
                            9.0,
                            payload.max_daily_hours,
                        ),
                }
            )

    now = datetime.now(UTC)

    run_result = await q.insert(pg, wfm_optimizer_runs, {
            "queue_key":
                payload.queue_key,
            "date_from":
                date_from,
            "date_to":
                date_to,
            "recommendation_count":
                len(
                    recommendations
                ),
            "generated_by":
                actor_id,
            "created_at":
                now,
        })

    run_id = str(
        run_result["_id"]
    )

    for item in recommendations:
        await q.insert(pg, wfm_schedule_recommendations, {
                "optimizer_run_id":
                    run_id,
                **item,
                "state":
                    "recommended",
                "created_at":
                    now,
            })

    return {
        "optimizer_run_id":
            run_id,
        "recommendations":
            recommendations,
        "total":
            len(
                recommendations
            ),
    }


async def create_leave(payload, user_id: str):
    pg = await current_pg()
    starts_at = _parse(
        payload.starts_at
    )

    ends_at = _parse(
        payload.ends_at
    )

    if ends_at <= starts_at:
        raise HTTPException(
            status_code=400,
            detail="Leave end must be after start",
        )

    now = datetime.now(UTC)

    result = await q.insert(pg, wfm_leave_requests, {
            "user_id":
                user_id,
            "starts_at":
                starts_at,
            "ends_at":
                ends_at,
            "leave_type":
                payload.leave_type,
            "reason":
                payload.reason,
            "state":
                "pending",
            "created_at":
                now,
            "updated_at":
                now,
        })

    return serialize(
        await q.get(pg, wfm_leave_requests, wfm_leave_requests.c.id == str(result["_id"]))
    ) or {}


async def decide_leave(leave_id: str, payload, actor_id: str):
    pg = await current_pg()
    if not is_object_id(
        leave_id
    ):
        raise HTTPException(
            status_code=404,
            detail="Leave request not found",
        )

    now = datetime.now(UTC)

    result = await q.update_one(pg, wfm_leave_requests, wfm_leave_requests.c.id == str(leave_id), wfm_leave_requests.c.state == "pending", set_={
                "state":
                    payload.decision,
                "decision_notes":
                    payload.notes,
                "decided_by":
                    actor_id,
                "decided_at":
                    now,
                "updated_at":
                    now,
            })

    if result is None:
        raise HTTPException(
            status_code=404,
            detail="Pending leave request not found",
        )

    return serialize(
        await q.get(pg, wfm_leave_requests, wfm_leave_requests.c.id == str(leave_id))
    ) or {}


async def create_swap(payload, user_id: str):
    pg = await current_pg()
    if not is_object_id(
        payload.offered_shift_id
    ):
        raise HTTPException(
            status_code=404,
            detail="Offered shift not found",
        )

    offered = await q.get(pg, wfm_shifts, wfm_shifts.c.id == str(payload.offered_shift_id), wfm_shifts.c.user_id == user_id)

    if offered is None:
        raise HTTPException(
            status_code=404,
            detail="Offered shift not found for current user",
        )

    requested_shift = None

    if payload.requested_shift_id:
        if not is_object_id(
            payload.requested_shift_id
        ):
            raise HTTPException(
                status_code=404,
                detail="Requested shift not found",
            )

        requested_shift = await q.get(pg, wfm_shifts, wfm_shifts.c.id == str(payload.requested_shift_id))

        if requested_shift is None:
            raise HTTPException(
                status_code=404,
                detail="Requested shift not found",
            )

    now = datetime.now(UTC)

    result = await q.insert(pg, wfm_shift_swap_requests, {
            **payload.model_dump(),
            "offered_user_id":
                user_id,
            "requested_user_id": (
                payload.requested_user_id
                or
                (
                    requested_shift.get(
                        "user_id"
                    )
                    if requested_shift
                    else None
                )
            ),
            "state":
                "pending",
            "created_at":
                now,
            "updated_at":
                now,
        })

    return serialize(
        await q.get(pg, wfm_shift_swap_requests, wfm_shift_swap_requests.c.id == str(result["_id"]))
    ) or {}


async def decide_swap(swap_id: str, payload, actor_id: str):
    pg = await current_pg()
    if not is_object_id(
        swap_id
    ):
        raise HTTPException(
            status_code=404,
            detail="Shift swap not found",
        )

    swap = await q.get(pg, wfm_shift_swap_requests, wfm_shift_swap_requests.c.id == str(swap_id), wfm_shift_swap_requests.c.state == "pending")

    if swap is None:
        raise HTTPException(
            status_code=404,
            detail="Pending shift swap not found",
        )

    now = datetime.now(UTC)

    if payload.decision == "approved":
        offered = await q.get(pg, wfm_shifts, wfm_shifts.c.id == str(swap[
                            "offered_shift_id"
                        ]))

        requested = None

        if swap.get(
            "requested_shift_id"
        ) and is_object_id(
            swap[
                "requested_shift_id"
            ]
        ):
            requested = await q.get(pg, wfm_shifts, wfm_shifts.c.id == str(swap[
                                "requested_shift_id"
                            ]))

        if offered is None:
            raise HTTPException(
                status_code=409,
                detail="Offered shift no longer exists",
            )

        target_user = (
            swap.get(
                "requested_user_id"
            )
            or
            (
                requested.get(
                    "user_id"
                )
                if requested
                else None
            )
        )

        if not target_user:
            raise HTTPException(
                status_code=409,
                detail="Shift swap target user is missing",
            )

        offered_user = offered[
            "user_id"
        ]

        await q.update_one(pg, wfm_shifts, wfm_shifts.c.id == str(offered[
                        "_id"
                    ]), set_={
                    "user_id":
                        target_user,
                    "updated_at":
                        now,
                })

        if requested:
            await q.update_one(pg, wfm_shifts, wfm_shifts.c.id == str(requested[
                            "_id"
                        ]), set_={
                        "user_id":
                            offered_user,
                        "updated_at":
                            now,
                    })

    await q.update_one(pg, wfm_shift_swap_requests, wfm_shift_swap_requests.c.id == str(swap[
                    "_id"
                ]), set_={
                "state":
                    payload.decision,
                "decision_notes":
                    payload.notes,
                "decided_by":
                    actor_id,
                "decided_at":
                    now,
                "updated_at":
                    now,
            })

    return serialize(
        await q.get(pg, wfm_shift_swap_requests, wfm_shift_swap_requests.c.id == str(swap[
                        "_id"
                    ]))
    ) or {}

