import hashlib
import hmac
import os
import re
from datetime import UTC, datetime

from app.db.base import is_object_id, object_id
from fastapi import HTTPException

from app.modules.devops.service import serialize
from app.db import query as q
from app.db.engine import current_pg
from app.db.compat import conds, order
from app.db.tables.canonical_transcripts import canonical_transcript_segments, canonical_transcripts
from app.db.tables.conversation_intelligence import conversation_compliance_flags, conversation_dlp_tokens, conversation_intelligence_runs, conversation_intents, conversation_qa_scores, conversation_sentiment


POSITIVE = {
    "good",
    "great",
    "excellent",
    "thanks",
    "thank",
    "resolved",
    "happy",
    "helpful",
    "perfect",
    "awesome",
}

NEGATIVE = {
    "bad",
    "poor",
    "angry",
    "upset",
    "issue",
    "problem",
    "failed",
    "failure",
    "terrible",
    "worst",
    "cancel",
    "complaint",
}

INTENTS = {
    "billing": {
        "invoice",
        "billing",
        "payment",
        "refund",
        "credit",
        "charge",
    },
    "technical_support": {
        "error",
        "failed",
        "failure",
        "bug",
        "issue",
        "not working",
        "unable",
    },
    "renewal": {
        "renew",
        "renewal",
        "contract",
        "expiry",
        "extend",
    },
    "cancellation": {
        "cancel",
        "terminate",
        "close account",
        "stop service",
    },
    "sales": {
        "price",
        "pricing",
        "quote",
        "upgrade",
        "plan",
        "buy",
    },
}

PII_PATTERNS = {
    "email":
        re.compile(
            r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b",
            re.IGNORECASE,
        ),
    "pan_india":
        re.compile(
            r"\b[A-Z]{5}[0-9]{4}[A-Z]\b",
            re.IGNORECASE,
        ),
    "aadhaar_candidate":
        re.compile(
            r"(?<!\d)(?:\d[\s-]?){11}\d(?!\d)"
        ),
    "card_candidate":
        re.compile(
            r"(?<!\d)(?:\d[ -]*?){13,19}(?!\d)"
        ),
}


def _token_key():
    secret = os.getenv(
        "PRACSUPPORT_DLP_TOKEN_SECRET"
    )

    if not secret:
        return None

    return secret.encode(
        "utf-8"
    )


def _tokenize(value: str):
    key = _token_key()

    if key is None:
        return None

    digest = hmac.new(
        key,
        value.encode(
            "utf-8"
        ),
        hashlib.sha256,
    ).hexdigest()

    return (
        "tok_"
        +
        digest[
            :32
        ]
    )


def _mask_text(text: str):
    masked = text
    findings = []

    for detector, pattern in PII_PATTERNS.items():
        matches = list(
            pattern.finditer(
                masked
            )
        )

        for match in reversed(
            matches
        ):
            original = match.group(
                0
            )

            token = _tokenize(
                original
            )

            replacement = (
                token
                if token
                else (
                    "[REDACTED:"
                    +
                    detector.upper()
                    +
                    "]"
                )
            )

            masked = (
                masked[
                    :match.start()
                ]
                +
                replacement
                +
                masked[
                    match.end():
                ]
            )

            findings.append(
                {
                    "detector":
                        detector,
                    "token":
                        token,
                    "sha256":
                        hashlib.sha256(
                            original.encode(
                                "utf-8"
                            )
                        ).hexdigest(),
                }
            )

    return (
        masked,
        findings,
    )


def _sentiment(text: str):
    tokens = {
        token.lower()
        for token in re.findall(
            r"[A-Za-z']+",
            text,
        )
    }

    positive = len(
        tokens
        &
        POSITIVE
    )

    negative = len(
        tokens
        &
        NEGATIVE
    )

    raw = positive - negative

    if raw >= 2:
        label = "positive"
    elif raw <= -2:
        label = "negative"
    else:
        label = "neutral"

    score = max(
        -1.0,
        min(
            1.0,
            raw
            /
            5.0,
        ),
    )

    return {
        "label":
            label,
        "score":
            score,
        "positive_hits":
            positive,
        "negative_hits":
            negative,
    }


def _intent(text: str):
    lower = text.lower()
    scores = {}

    for intent, terms in INTENTS.items():
        score = sum(
            1
            for term in terms
            if term in lower
        )

        if score:
            scores[
                intent
            ] = score

    if not scores:
        return {
            "intent":
                "general",
            "confidence":
                0.3,
            "scores":
                {},
        }

    top_intent, top_score = sorted(
        scores.items(),
        key=lambda item: (
            -item[
                1
            ],
            item[
                0
            ],
        ),
    )[
        0
    ]

    total = sum(
        scores.values()
    )

    return {
        "intent":
            top_intent,
        "confidence":
            min(
                1.0,
                top_score
                /
                max(
                    1,
                    total,
                ),
            ),
        "scores":
            scores,
    }


def _qa_score(text: str, segments: list[dict]):
    score = 100.0
    flags = []

    lower = text.lower()

    if "thank" not in lower:
        score -= 5.0
        flags.append(
            "no_thanks_detected"
        )

    if len(
        text.strip()
    ) < 40:
        score -= 10.0
        flags.append(
            "very_short_interaction"
        )

    agent_segments = [
        row
        for row in segments
        if str(
            row.get(
                "speaker",
                ""
            )
        ).lower()
        ==
        "agent"
    ]

    if not agent_segments:
        score -= 20.0
        flags.append(
            "no_agent_speaker_segments"
        )

    return {
        "score":
            max(
                0.0,
                score,
            ),
        "flags":
            flags,
    }


async def run_intelligence(payload, actor_id: str):
    pg = await current_pg()
    transcript = None

    if payload.transcript_id and is_object_id(
        payload.transcript_id
    ):
        transcript = await q.get(pg, canonical_transcripts, *conds(canonical_transcripts, {
                "_id":
                    object_id(
                        payload.transcript_id
                    )
            }))
    else:
        transcript = await q.get(pg, canonical_transcripts, *conds(canonical_transcripts, {
                "call_id":
                    payload.call_id
            }), order_by=order(canonical_transcripts, [
                (
                    "version",
                    -1,
                )
            ]))

    if transcript is None:
        raise HTTPException(
            status_code=404,
            detail="Canonical transcript not found",
        )

    transcript_id = str(
        transcript[
            "_id"
        ]
    )

    segments = await q.find(pg, canonical_transcript_segments, *conds(canonical_transcript_segments, {
            "transcript_id":
                transcript_id
        }), order_by=order(canonical_transcript_segments, [("sequence", 1)]), limit=100000)

    text = str(
        transcript.get(
            "plain_text",
            ""
        )
    )

    sentiment = _sentiment(
        text
    )

    intent = _intent(
        text
    )

    qa = _qa_score(
        text,
        segments,
    )

    masked, dlp_findings = _mask_text(
        text
    )

    now = datetime.now(UTC)

    run_result = await q.insert(pg, conversation_intelligence_runs, {
            "call_id":
                payload.call_id,
            "transcript_id":
                transcript_id,
            "sentiment":
                sentiment,
            "intent":
                intent,
            "qa":
                qa,
            "dlp_finding_count":
                len(
                    dlp_findings
                ),
            "masked_text":
                masked,
            "engine":
                "deterministic-v1",
            "created_by":
                actor_id,
            "created_at":
                now,
        })

    run_id = str(
        run_result["_id"]
    )

    await q.insert(pg, conversation_sentiment, {
            "run_id":
                run_id,
            "call_id":
                payload.call_id,
            **sentiment,
            "created_at":
                now,
        })

    await q.insert(pg, conversation_intents, {
            "run_id":
                run_id,
            "call_id":
                payload.call_id,
            **intent,
            "created_at":
                now,
        })

    await q.insert(pg, conversation_qa_scores, {
            "run_id":
                run_id,
            "call_id":
                payload.call_id,
            **qa,
            "created_at":
                now,
        })

    for finding in dlp_findings:
        await q.insert(pg, conversation_dlp_tokens, {
                "run_id":
                    run_id,
                "call_id":
                    payload.call_id,
                **finding,
                "created_at":
                    now,
            })

    compliance_flags = []

    if sentiment[
        "label"
    ] == "negative":
        compliance_flags.append(
            {
                "flag":
                    "negative_customer_sentiment",
                "severity":
                    "medium",
            }
        )

    if intent[
        "intent"
    ] == "cancellation":
        compliance_flags.append(
            {
                "flag":
                    "cancellation_intent",
                "severity":
                    "high",
            }
        )

    if len(
        dlp_findings
    ) > 0:
        compliance_flags.append(
            {
                "flag":
                    "sensitive_data_detected",
                "severity":
                    "high",
            }
        )

    for flag in compliance_flags:
        await q.insert(pg, conversation_compliance_flags, {
                "run_id":
                    run_id,
                "call_id":
                    payload.call_id,
                **flag,
                "state":
                    "open",
                "created_at":
                    now,
            })

    return {
        "run_id":
            run_id,
        "sentiment":
            sentiment,
        "intent":
            intent,
        "qa":
            qa,
        "masked_text":
            masked,
        "dlp_findings":
            dlp_findings,
        "compliance_flags":
            compliance_flags,
    }

