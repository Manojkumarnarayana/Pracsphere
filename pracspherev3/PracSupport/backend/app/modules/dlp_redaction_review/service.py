from datetime import UTC, datetime

from app.db.base import is_object_id
from fastapi import HTTPException

from app.modules.devops.service import serialize
from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.dlp_redaction_review import dlp_redaction_approvals, dlp_redaction_reviews
from app.db.tables.auto_audio_redaction import automatic_redaction_runs, recording_redaction_jobs


async def create_review(payload, actor_id: str):
    pg = await current_pg()
    if not is_object_id(
        payload.automatic_redaction_run_id
    ):
        raise HTTPException(
            status_code=404,
            detail="Automatic redaction run not found",
        )

    run = await q.get(pg, automatic_redaction_runs, automatic_redaction_runs.c.id == str(payload.automatic_redaction_run_id))

    if run is None:
        raise HTTPException(
            status_code=404,
            detail="Automatic redaction run not found",
        )

    now = datetime.now(UTC)

    existing = await q.get(pg, dlp_redaction_reviews, dlp_redaction_reviews.c.automatic_redaction_run_id == payload.automatic_redaction_run_id, dlp_redaction_reviews.c.state.in_([
                    "pending",
                    "changes_requested",
                ]))

    if existing:
        return serialize(
            existing
        ) or {}

    result = await q.insert(pg, dlp_redaction_reviews, {
            **payload.model_dump(),
            "intervals":
                run.get(
                    "intervals",
                    [],
                ),
            "state":
                "pending",
            "created_by":
                actor_id,
            "created_at":
                now,
            "updated_at":
                now,
        })

    return serialize(
        await q.get(pg, dlp_redaction_reviews, dlp_redaction_reviews.c.id == str(result["_id"]))
    ) or {}


async def decide(review_id: str, payload, actor_id: str):
    pg = await current_pg()
    if not is_object_id(
        review_id
    ):
        raise HTTPException(
            status_code=404,
            detail="DLP review not found",
        )

    review = await q.get(pg, dlp_redaction_reviews, dlp_redaction_reviews.c.id == str(review_id))

    if review is None:
        raise HTTPException(
            status_code=404,
            detail="DLP review not found",
        )

    now = datetime.now(UTC)

    state = {
        "approve":
            "approved",
        "reject":
            "rejected",
        "request_changes":
            "changes_requested",
    }[
        payload.decision
    ]

    await q.update_one(pg, dlp_redaction_reviews, dlp_redaction_reviews.c.id == str(review[
                    "_id"
                ]), set_={
                "state":
                    state,
                "decision":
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

    await q.insert(pg, dlp_redaction_approvals, {
            "review_id":
                review_id,
            "automatic_redaction_run_id":
                review[
                    "automatic_redaction_run_id"
                ],
            "recording_id":
                review[
                    "recording_id"
                ],
            "decision":
                payload.decision,
            "notes":
                payload.notes,
            "created_by":
                actor_id,
            "created_at":
                now,
        })

    if payload.decision == "approve":
        run = await q.get(pg, automatic_redaction_runs, automatic_redaction_runs.c.id == str(review[
                            "automatic_redaction_run_id"
                        ]))

        if run:
            existing_job = await q.get(pg, recording_redaction_jobs, recording_redaction_jobs.c.source_run_id == review[
                            "automatic_redaction_run_id"
                        ], recording_redaction_jobs.c.state.in_([
                            "queued",
                            "processing",
                            "completed",
                        ]))

            if existing_job is None and run.get(
                "intervals"
            ):
                await q.insert(pg, recording_redaction_jobs, {
                        "recording_id":
                            review[
                                "recording_id"
                            ],
                        "intervals": [
                            {
                                "start_seconds":
                                    item[
                                        "start_seconds"
                                    ],
                                "end_seconds":
                                    item[
                                        "end_seconds"
                                    ],
                            }
                            for item in run[
                                "intervals"
                            ]
                        ],
                        "state":
                            "queued",
                        "source":
                            "dlp_approved",
                        "source_run_id":
                            review[
                                "automatic_redaction_run_id"
                            ],
                        "review_id":
                            review_id,
                        "created_by":
                            actor_id,
                        "created_at":
                            now,
                        "updated_at":
                            now,
                    })

    return serialize(
        await q.get(pg, dlp_redaction_reviews, dlp_redaction_reviews.c.id == str(review[
                        "_id"
                    ]))
    ) or {}


async def pending():
    pg = await current_pg()
    items = await q.find(pg, dlp_redaction_reviews, dlp_redaction_reviews.c.state.in_([
                    "pending",
                    "changes_requested",
                ]), order_by=dlp_redaction_reviews.c.created_at.asc().nulls_first(), limit=10000)

    return [
        serialize(
            item
        ) or {}
        for item in items
    ]

