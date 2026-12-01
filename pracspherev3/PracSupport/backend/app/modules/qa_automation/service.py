import hashlib
from collections import defaultdict
from datetime import UTC, datetime

from app.modules.devops.service import serialize
from app.db import query as q
from app.db.engine import current_pg
from app.db.compat import conds, order, match_of, update_args
from app.db.tables.agent_assist import omnichannel_conversations
from app.db.tables.qa_automation import qa_sampled_interactions, qa_sampling_jobs, qa_sampling_rules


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


async def upsert_rule(payload, actor_id: str):
    pg = await current_pg()
    now = datetime.now(UTC)

    await q.upsert(pg, qa_sampling_rules, match=match_of({
            "key":
                payload.key.upper()
        }), **update_args(qa_sampling_rules, {
            "$set": {
                "sample_percent":
                    payload.sample_percent,
                "min_per_agent":
                    payload.min_per_agent,
                "channels": [
                    value.lower()
                    for value in payload.channels
                ],
                "scorecard_key":
                    payload.scorecard_key.upper(),
                "active":
                    payload.active,
                "updated_by":
                    actor_id,
                "updated_at":
                    now,
            },
            "$setOnInsert": {
                "key":
                    payload.key.upper(),
                "created_by":
                    actor_id,
                "created_at":
                    now,
            },
        }))

    return serialize(
        await q.get(pg, qa_sampling_rules, *conds(qa_sampling_rules, {
                "key":
                    payload.key.upper()
            }))
    ) or {}


def _stable_select(identifier: str, percent: float):
    digest = hashlib.sha256(
        identifier.encode(
            "utf-8"
        )
    ).hexdigest()

    bucket = int(
        digest[
            :8
        ],
        16,
    ) % 10000

    threshold = int(
        percent
        *
        100
    )

    return bucket < threshold


async def run_sampling(payload, actor_id: str):
    pg = await current_pg()
    rule = await q.get(pg, qa_sampling_rules, *conds(qa_sampling_rules, {
            "key":
                payload.rule_key.upper(),
            "active":
                True,
        }))

    if rule is None:
        raise ValueError(
            "QA sampling rule not found"
        )

    date_from = _parse(
        payload.date_from
    )

    date_to = _parse(
        payload.date_to
    )

    query = {
        "created_at": {
            "$gte":
                date_from,
            "$lte":
                date_to,
        }
    }

    channels = rule.get(
        "channels",
        [],
    )

    if channels:
        query[
            "channel"
        ] = {
            "$in":
                channels
        }

    conversations = await q.find(pg, omnichannel_conversations, *conds(omnichannel_conversations, query), order_by=order(omnichannel_conversations, [("created_at", 1)]), limit=50000)

    by_agent = defaultdict(
        list
    )

    for conversation in conversations:
        agent_id = conversation.get(
            "assigned_agent_user_id"
        )

        if not agent_id:
            continue

        by_agent[
            agent_id
        ].append(
            conversation
        )

    selected = []

    for agent_id, items in by_agent.items():
        agent_selected = []

        for item in items:
            identifier = str(
                item[
                    "_id"
                ]
            )

            if _stable_select(
                identifier,
                float(
                    rule.get(
                        "sample_percent",
                        10,
                    )
                ),
            ):
                agent_selected.append(
                    item
                )

        minimum = int(
            rule.get(
                "min_per_agent",
                1,
            )
        )

        if len(
            agent_selected
        ) < minimum:
            known = {
                str(
                    item[
                        "_id"
                    ]
                )
                for item in agent_selected
            }

            for item in items:
                if str(
                    item[
                        "_id"
                    ]
                ) in known:
                    continue

                agent_selected.append(
                    item
                )

                if len(
                    agent_selected
                ) >= minimum:
                    break

        selected.extend(
            (
                agent_id,
                item,
            )
            for item in agent_selected
        )

    now = datetime.now(UTC)

    run_result = await q.insert(pg, qa_sampling_jobs, {
            "rule_key":
                rule[
                    "key"
                ],
            "date_from":
                date_from,
            "date_to":
                date_to,
            "selected_count":
                len(
                    selected
                ),
            "state":
                "completed",
            "created_by":
                actor_id,
            "created_at":
                now,
            "completed_at":
                now,
        })

    run_id = str(
        run_result["_id"]
    )

    output = []

    for agent_id, conversation in selected:
        existing = await q.get(pg, qa_sampled_interactions, *conds(qa_sampled_interactions, {
                "conversation_id":
                    str(
                        conversation[
                            "_id"
                        ]
                    ),
                "rule_key":
                    rule[
                        "key"
                    ],
            }))

        if existing:
            output.append(
                serialize(
                    existing
                ) or {}
            )
            continue

        result = await q.insert(pg, qa_sampled_interactions, {
                "sampling_job_id":
                    run_id,
                "rule_key":
                    rule[
                        "key"
                    ],
                "scorecard_key":
                    rule[
                        "scorecard_key"
                    ],
                "conversation_id":
                    str(
                        conversation[
                            "_id"
                        ]
                    ),
                "agent_user_id":
                    agent_id,
                "channel":
                    conversation.get(
                        "channel"
                    ),
                "state":
                    "pending_review",
                "created_at":
                    now,
            })

        output.append(
            serialize(
                await q.get(pg, qa_sampled_interactions, *conds(qa_sampled_interactions, {
                        "_id":
                            result["_id"]
                    }))
            ) or {}
        )

    return {
        "sampling_job_id":
            run_id,
        "items":
            output,
        "total":
            len(
                output
            ),
    }

