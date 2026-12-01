import re
from datetime import UTC, datetime

from app.modules.content_security.service import DETECTORS
from app.modules.devops.service import serialize
from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.dlp_redaction import dlp_redaction_jobs, dlp_redaction_policies, dlp_redaction_results


async def upsert_policy(payload, actor_id: str):
    pg = await current_pg()
    now = datetime.now(UTC)

    await q.upsert(pg, dlp_redaction_policies, match={
            "key":
                payload.key.upper()
        }, set_={
                "detectors":
                    payload.detectors,
                "replacement":
                    payload.replacement,
                "preserve_last":
                    payload.preserve_last,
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
        await q.get(pg, dlp_redaction_policies, dlp_redaction_policies.c.key == payload.key.upper())
    ) or {}


def _mask(
    value: str,
    replacement: str,
    preserve_last: int,
):
    if preserve_last <= 0:
        return replacement

    compact = re.sub(
        r"\s+",
        "",
        value,
    )

    if len(
        compact
    ) <= preserve_last:
        return replacement

    return (
        replacement
        +
        compact[
            -preserve_last:
        ]
    )


def redact_text(
    text: str,
    *,
    detectors: list[str],
    replacement: str,
    preserve_last: int,
):
    output = text
    findings = []

    for detector in detectors:
        pattern = DETECTORS.get(
            detector
        )

        if pattern is None:
            continue

        matches = list(
            pattern.finditer(
                output
            )
        )

        if not matches:
            continue

        findings.append(
            {
                "detector":
                    detector,
                "count":
                    len(
                        matches
                    ),
            }
        )

        output = pattern.sub(
            lambda match: _mask(
                match.group(
                    0
                ),
                replacement,
                preserve_last,
            ),
            output,
        )

    return (
        output,
        findings,
    )


async def redact(payload, actor_id: str):
    pg = await current_pg()
    policy = await q.get(pg, dlp_redaction_policies, dlp_redaction_policies.c.key == payload.policy_key.upper(), dlp_redaction_policies.c.active == True)

    if policy is None:
        raise ValueError(
            "DLP redaction policy not found"
        )

    now = datetime.now(UTC)

    job_result = await q.insert(pg, dlp_redaction_jobs, {
            "policy_key":
                policy[
                    "key"
                ],
            "source_type":
                payload.source_type,
            "source_identifier":
                payload.source_identifier,
            "state":
                "processing",
            "created_by":
                actor_id,
            "created_at":
                now,
        })

    redacted, findings = redact_text(
        payload.text,
        detectors=
            policy.get(
                "detectors",
                [],
            ),
        replacement=
            policy.get(
                "replacement",
                "[REDACTED]",
            ),
        preserve_last=
            int(
                policy.get(
                    "preserve_last",
                    0,
                )
            ),
    )

    result = await q.insert(pg, dlp_redaction_results, {
            "job_id":
                str(
                    job_result["_id"]
                ),
            "policy_key":
                policy[
                    "key"
                ],
            "source_type":
                payload.source_type,
            "source_identifier":
                payload.source_identifier,
            "redacted_text":
                redacted,
            "findings":
                findings,
            "created_at":
                now,
        })

    await q.update_one(pg, dlp_redaction_jobs, dlp_redaction_jobs.c.id == str(job_result["_id"]), set_={
                "state":
                    "completed",
                "result_id":
                    str(
                        result["_id"]
                    ),
                "completed_at":
                    now,
            })

    return serialize(
        await q.get_by_id(pg, dlp_redaction_results, result["_id"])
    ) or {}


