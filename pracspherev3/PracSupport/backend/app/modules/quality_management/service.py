from datetime import UTC, datetime

from app.db.base import is_object_id
from fastapi import HTTPException

from app.modules.devops.service import serialize
from app.db import query as q
from app.db import tenancy
from sqlalchemy import case, func, select
from app.db.engine import current_pg
from app.db.tables.quality_management import qa_review_answers, qa_reviews, qa_scorecards
from app.db.compat import conds
from app.db.tables.qa_review import qa_calibration_sessions


async def upsert_scorecard(payload, actor_id: str):
    pg = await current_pg()
    now = datetime.now(UTC)

    await q.upsert(pg, qa_scorecards, match={
            "key":
                payload.key.upper()
        }, set_={
                "name":
                    payload.name,
                "sections":
                    payload.sections,
                "passing_score":
                    payload.passing_score,
                "active":
                    payload.active,
                "updated_by":
                    actor_id,
                "updated_at":
                    now,
            }, set_on_insert={
                "key":
                    payload.key.upper(),
                "created_by":
                    actor_id,
                "created_at":
                    now,
            })

    return serialize(
        await q.get(pg, qa_scorecards, qa_scorecards.c.key == payload.key.upper())
    ) or {}


def _score_answers(scorecard: dict, answers: dict):
    earned = 0.0
    possible = 0.0
    details = []

    for section in scorecard.get(
        "sections",
        [],
    ):
        for item in section.get(
            "questions",
            [],
        ):
            key = str(
                item.get(
                    "key",
                    "",
                )
            )

            weight = float(
                item.get(
                    "weight",
                    1,
                )
            )

            possible += weight

            answer = answers.get(
                key
            )

            if isinstance(
                answer,
                bool,
            ):
                ratio = (
                    1.0
                    if answer
                    else 0.0
                )
            elif isinstance(
                answer,
                (
                    int,
                    float,
                ),
            ):
                maximum = float(
                    item.get(
                        "max",
                        5,
                    )
                )

                ratio = min(
                    1.0,
                    max(
                        0.0,
                        float(
                            answer
                        )
                        /
                        max(
                            1.0,
                            maximum,
                        ),
                    ),
                )
            else:
                ratio = 0.0

            earned += (
                weight
                *
                ratio
            )

            details.append(
                {
                    "key":
                        key,
                    "answer":
                        answer,
                    "weight":
                        weight,
                    "ratio":
                        ratio,
                }
            )

    score = (
        100.0
        *
        earned
        /
        possible
        if possible
        else 0.0
    )

    return (
        score,
        details,
    )


async def create_review(payload, reviewer_id: str):
    pg = await current_pg()
    scorecard = await q.get(pg, qa_scorecards, qa_scorecards.c.key == payload.scorecard_key.upper(), qa_scorecards.c.active == True)

    if scorecard is None:
        raise HTTPException(
            status_code=404,
            detail="QA scorecard not found",
        )

    score, details = _score_answers(
        scorecard,
        payload.answers,
    )

    now = datetime.now(UTC)

    result = await q.insert(pg, qa_reviews, {
            "scorecard_key":
                scorecard[
                    "key"
                ],
            "conversation_id":
                payload.conversation_id,
            "agent_user_id":
                payload.agent_user_id,
            "reviewer_user_id":
                reviewer_id,
            "score":
                score,
            "passing_score":
                float(
                    scorecard.get(
                        "passing_score",
                        80,
                    )
                ),
            "passed":
                score
                >=
                float(
                    scorecard.get(
                        "passing_score",
                        80,
                    )
                ),
            "comments":
                payload.comments,
            "reviewed_at":
                now,
            "created_at":
                now,
            "updated_at":
                now,
        })

    review_id = str(
        result["_id"]
    )

    for detail in details:
        await q.insert(pg, qa_review_answers, {
                "review_id":
                    review_id,
                **detail,
                "created_at":
                    now,
            })

    return serialize(
        await q.get(pg, qa_reviews, qa_reviews.c.id == str(result["_id"]))
    ) or {}


async def create_calibration(payload, actor_id: str):
    pg = await current_pg()
    if not is_object_id(
        payload.review_id
    ):
        raise HTTPException(
            status_code=404,
            detail="QA review not found",
        )

    review = await q.get(pg, qa_reviews, qa_reviews.c.id == str(payload.review_id))

    if review is None:
        raise HTTPException(
            status_code=404,
            detail="QA review not found",
        )

    now = datetime.now(UTC)

    result = await q.insert(pg, qa_calibration_sessions, {
            "review_id":
                payload.review_id,
            "participant_user_ids":
                payload.participant_user_ids,
            "notes":
                payload.notes,
            "created_by":
                actor_id,
            "created_at":
                now,
            "updated_at":
                now,
        })

    return serialize(
        await q.get(pg, qa_calibration_sessions, *conds(qa_calibration_sessions, {
                "_id":
                    result["_id"]
            }))
    ) or {}


async def qa_summary():
    pg = await current_pg()
    t = qa_reviews
    average = func.avg(t.c.score)
    stmt = (
        select(
            t.c.agent_user_id,
            func.count(),
            average,
            func.coalesce(func.sum(case((t.c.passed.is_(True), 1), else_=0)), 0),
        )
        .where(tenancy.where(t))
        .group_by(t.c.agent_user_id)
        .order_by(average.desc().nulls_last())
        .limit(10000)
    )
    rows = [
        {"_id": r[0], "reviews": r[1], "average_score": r[2], "passed": r[3]}
        for r in (await pg.execute(stmt)).all()
    ]

    return [
        {
            "agent_user_id":
                row[
                    "_id"
                ],
            "reviews":
                row[
                    "reviews"
                ],
            "average_score":
                row.get(
                    "average_score"
                ),
            "passed":
                row.get(
                    "passed",
                    0,
                ),
        }
        for row in rows
    ]

