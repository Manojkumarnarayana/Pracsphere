from datetime import UTC, datetime

from app.modules.agent_assist.service import classify_text
from app.db import query as q
from app.db.engine import current_pg
from app.db.compat import conds, order
from app.db.tables.streaming_intelligence import streaming_coaching_events, streaming_transcript_events


def _suggest(
    text: str,
    classification: dict,
):
    lower = text.lower()

    suggestions = []

    if classification.get(
        "sentiment"
    ) == "negative":
        suggestions.append(
            "Acknowledge the customer's concern and state the next concrete action."
        )

    if classification.get(
        "priority_hint"
    ) in {
        "P1",
        "P2",
    }:
        suggestions.append(
            "Confirm business impact, affected users, environment and workaround."
        )

    if "refund" in lower or "invoice" in lower:
        suggestions.append(
            "Confirm invoice/reference number before discussing payment or refund status."
        )

    if "password" in lower or "login" in lower:
        suggestions.append(
            "Verify identity and account state before access remediation."
        )

    if not suggestions:
        suggestions.append(
            "Restate the customer's objective and confirm the next step."
        )

    return suggestions[
        :3
    ]


async def process_stream_event(
    *,
    session_id: str,
    call_id: str | None,
    user_id: str,
    event_type: str,
    payload: dict,
):
    pg = await current_pg()
    now = datetime.now(UTC)

    text = str(
        payload.get(
            "text",
            ""
        )
    )

    sequence = payload.get(
        "sequence"
    )

    speaker = payload.get(
        "speaker"
    )

    event_result = await q.insert(pg, streaming_transcript_events, {
            "session_id":
                session_id,
            "call_id":
                call_id,
            "user_id":
                user_id,
            "event_type":
                event_type,
            "text":
                text,
            "speaker":
                speaker,
            "sequence":
                sequence,
            "created_at":
                now,
        })

    recent = await q.find(pg, streaming_transcript_events, *conds(streaming_transcript_events, {
            "session_id":
                session_id,
        }), order_by=order(streaming_transcript_events, [("created_at", -1)]), limit=30)

    recent.reverse()

    combined = " ".join(
        str(
            item.get(
                "text",
                ""
            )
        )
        for item in recent
    )[
        -12000:
    ]

    classification = classify_text(
        combined
    )

    suggestions = _suggest(
        combined,
        classification,
    )

    coaching_result = await q.insert(pg, streaming_coaching_events, {
            "session_id":
                session_id,
            "call_id":
                call_id,
            "source_event_id":
                str(
                    event_result["_id"]
                ),
            "classification":
                classification,
            "suggestions":
                suggestions,
            "created_at":
                now,
        })

    return {
        "id":
            str(
                coaching_result["_id"]
            ),
        "classification":
            classification,
        "suggestions":
            suggestions,
    }

