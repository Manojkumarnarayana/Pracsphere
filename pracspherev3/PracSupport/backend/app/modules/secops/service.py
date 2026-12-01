import hashlib
import re
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError

from app.modules.devops.service import serialize
from app.modules.secops.incident_steps import (
    build_clear_incident_step_updates,
    build_incident_step_updates,
    incident_steps,
    lifecycle_view,
)
from app.modules.secops.schema import (
    SecurityIncidentCreate,
    SecurityIncidentTransition,
    ThreatDetectionRuleCreate,
)
from app.db.compat import dict_conds, order
from app.db import query as q
from app.db.base import metadata
from app.db.compat import insert_unique
from app.db.engine import current_pg
from app.db.tables.secops import security_counters, security_incident_activity, threat_detection_rules
from app.db.tables.ai_platform import security_incidents, threat_findings


# data sources already on PostgreSQL (the others are not read)
SOURCE_TIME_FIELDS = {
    "telemetry_logs":
        "observed_at",
    "operations_events":
        "observed_at",
    "metric_anomalies":
        "observed_at",
    "vulnerability_findings":
        "last_seen_at",
    "compliance_findings":
        "last_evaluated_at",
}


def _nested_get(
    document: dict,
    path: str,
):
    current: Any = document

    for part in path.split(
        "."
    ):
        if not isinstance(
            current,
            dict,
        ):
            return None

        if part not in current:
            return None

        current = current[
            part
        ]

    return current


def _matches(
    actual: Any,
    operator: str,
    expected: str,
):
    if operator == "contains":
        return (
            expected.lower()
            in
            str(
                actual
                if actual is not None
                else ""
            ).lower()
        )

    if operator == "regex":
        try:
            return bool(
                re.search(
                    expected,
                    str(
                        actual
                        if actual is not None
                        else ""
                    ),
                    re.IGNORECASE,
                )
            )
        except re.error:
            return False

    if operator == "eq":
        return str(
            actual
        ).lower() == expected.lower()

    if operator == "gte":
        try:
            return float(
                actual
            ) >= float(
                expected
            )
        except (
            TypeError,
            ValueError,
        ):
            return False

    if operator == "lte":
        try:
            return float(
                actual
            ) <= float(
                expected
            )
        except (
            TypeError,
            ValueError,
        ):
            return False

    return False


async def create_detection_rule(
    payload: ThreatDetectionRuleCreate,
    *,
    actor_id: str,
):
    pg = await current_pg()
    now = datetime.now(
        UTC
    )

    document = {
        **payload.model_dump(),
        "created_by":
            actor_id,
        "created_at":
            now,
        "updated_at":
            now,
    }

    try:
        result = await insert_unique(pg, threat_detection_rules, document)
    except IntegrityError as exc:
        raise HTTPException(
            status_code=409,
            detail="Threat detection rule key already exists",
        ) from exc

    return serialize(
        await q.get(pg, threat_detection_rules, threat_detection_rules.c.id == str(result["_id"]))
    ) or {}


async def list_detection_rules():
    pg = await current_pg()
    documents = await q.find(pg, threat_detection_rules, order_by=threat_detection_rules.c.name.asc().nulls_first(), limit=5000)

    return (
        [
            serialize(
                document
            ) or {}
            for document in documents
        ],
        len(
            documents
        ),
    )


async def _next_security_incident_number():
    pg = await current_pg()
    counter = await q.upsert(pg, security_counters, match={"key": "security_incident"}, inc={"sequence": 1})

    return (
        "SECINC"
        +
        str(
            int(
                counter[
                    "sequence"
                ]
            )
        ).zfill(
            7
        )
    )


async def create_security_incident(
    payload: SecurityIncidentCreate,
    *,
    actor_id: str,
):
    pg = await current_pg()
    now = datetime.now(
        UTC
    )

    number = await _next_security_incident_number()

    document = {
        "number":
            number,
        "title":
            payload.title,
        "description":
            payload.description,
        "severity":
            payload.severity,
        "state":
            "open",
        "threat_finding_ids":
            payload.threat_finding_ids,
        "ci_keys": [
            value.upper()
            for value in payload.ci_keys
        ],
        "assigned_to_user_id":
            payload.assigned_to_user_id,
        "opened_by":
            actor_id,
        "opened_at":
            now,
        "closed_at":
            None,
        "created_at":
            now,
        "updated_at":
            now,
    }

    result = await q.insert(pg, security_incidents, document)

    await q.insert(pg, security_incident_activity, {
            "security_incident_number":
                number,
            "action":
                "created",
            "state":
                "open",
            "notes":
                payload.description,
            "actor_id":
                actor_id,
            "created_at":
                now,
        })

    return serialize(
        await q.get(pg, security_incidents, security_incidents.c.id == str(result["_id"]))
    ) or {}


async def list_security_incidents():
    pg = await current_pg()
    documents = await q.find(pg, security_incidents, order_by=security_incidents.c.opened_at.desc().nulls_last(), limit=10000)

    return (
        [
            serialize(
                document
            ) or {}
            for document in documents
        ],
        len(
            documents
        ),
    )


async def get_security_incident_lifecycle(
    *,
    number: str,
):
    """The checklist view: steps, progress, locks with reasons, hints."""

    pg = await current_pg()
    incident = await q.get(pg, security_incidents, security_incidents.c.number == number)

    if incident is None:
        raise HTTPException(
            status_code=404,
            detail="Security incident not found",
        )

    return lifecycle_view(incident)


async def transition_security_incident(
    *,
    number: str,
    payload: SecurityIncidentTransition,
    actor_id: str,
):
    """Record a response step (any step, any order) or un-record it.

    HARD RULE 3: there is no forward-only state machine. ``state`` is derived
    from the recorded steps (see ``incident_steps``).
    """

    pg = await current_pg()
    incident = await q.get(pg, security_incidents, security_incidents.c.number == number)

    if incident is None:
        raise HTTPException(
            status_code=404,
            detail="Security incident not found",
        )

    current = incident.get("state", "open")
    target = payload.state
    now = datetime.now(UTC)
    existing = incident_steps(incident)

    if not payload.completed:
        if target not in existing:
            return serialize(incident) or {}

        updates = build_clear_incident_step_updates(
            incident,
            target,
            now=now,
        )
    else:
        if (
            target in existing
            and target != "open"
        ) or (
            target == "open"
            and "cancelled" not in existing
            and current == "open"
        ):
            # Already recorded: nothing to do (idempotent).
            return serialize(incident) or {}

        updates = build_incident_step_updates(
            incident,
            target,
            now=now,
            actor_id=actor_id,
            note=payload.notes,
        )

    document = await q.update_one(pg, security_incidents, security_incidents.c.id == incident["_id"], set_=updates)

    await q.insert(pg, security_incident_activity, {
            "security_incident_number": number,
            "action": "state_changed",
            "previous_state": current,
            "state": updates["state"],
            "step": target,
            "completed": payload.completed,
            "notes": payload.notes,
            "actor_id": actor_id,
            "created_at": now,
        })

    return serialize(document) or {}


async def list_threat_findings(
    *,
    state: str | None = "open",
):
    pg = await current_pg()
    query = []

    if state:
        query.append(threat_findings.c.state == state)

    documents = await q.find(pg, threat_findings, *query, order_by=threat_findings.c.detected_at.desc().nulls_last(), limit=20000)

    return (
        [
            serialize(
                document
            ) or {}
            for document in documents
        ],
        len(
            documents
        ),
    )


async def evaluate_detection_rule(
    rule: dict,
):
    pg = await current_pg()
    collection_name = rule[
        "data_source"
    ]

    if collection_name not in SOURCE_TIME_FIELDS:
        return {
            "rule_key":
                rule[
                    "key"
                ],
            "matched":
                0,
            "created":
                False,
        }

    time_field = SOURCE_TIME_FIELDS[
        collection_name
    ]

    cutoff = datetime.now(
        UTC
    ) - timedelta(
        minutes=
            int(
                rule.get(
                    "lookback_minutes",
                    15,
                )
            )
    )

    source = metadata.tables.get(collection_name)
    if source is not None:
        documents = await q.find(
            pg,
            source,
            *dict_conds(source, {time_field: {"$gte": cutoff}}),
            order_by=order(source, [(time_field, -1)]),
            limit=50000,
        )
    else:  # no table for this source name: nothing to match
        documents = []

    matches = [
        document
        for document in documents
        if _matches(
            _nested_get(
                document,
                rule[
                    "match_field"
                ],
            ),
            rule[
                "operator"
            ],
            rule[
                "value"
            ],
        )
    ]

    threshold = int(
        rule.get(
            "threshold",
            1,
        )
    )

    if len(
        matches
    ) < threshold:
        return {
            "rule_key":
                rule[
                    "key"
                ],
            "matched":
                len(
                    matches
                ),
            "created":
                False,
        }

    source_ids = sorted(
        str(
            item[
                "_id"
            ]
        )
        for item in matches[
            :100
        ]
    )

    digest = hashlib.sha256(
        (
            rule[
                "key"
            ]
            +
            ":"
            +
            ",".join(
                source_ids
            )
        ).encode(
            "utf-8"
        )
    ).hexdigest()

    dedupe_key = (
        f"{rule['key']}:"
        f"{digest}"
    )

    existing = await q.get(pg, threat_findings, threat_findings.c.dedupe_key == dedupe_key)

    if existing:
        return {
            "rule_key":
                rule[
                    "key"
                ],
            "matched":
                len(
                    matches
                ),
            "created":
                False,
            "duplicate":
                True,
        }

    ci_keys = sorted(
        {
            str(
                item.get(
                    "ci_key"
                )
            ).upper()
            for item in matches
            if item.get(
                "ci_key"
            )
        }
    )

    now = datetime.now(
        UTC
    )

    finding = {
        "dedupe_key":
            dedupe_key,
        "rule_key":
            rule[
                "key"
            ],
        "title":
            rule[
                "name"
            ],
        "severity":
            rule[
                "severity"
            ],
        "state":
            "open",
        "data_source":
            collection_name,
        "matched_count":
            len(
                matches
            ),
        "source_ids":
            source_ids,
        "ci_keys":
            ci_keys,
        "summary": (
            f"Rule {rule['key']} matched "
            f"{len(matches)} record(s) in "
            f"{collection_name}."
        ),
        "detected_at":
            now,
        "created_at":
            now,
        "updated_at":
            now,
    }

    result = await q.insert(pg, threat_findings, finding)

    incident_number = None

    if rule.get(
        "auto_create_incident",
        False,
    ):
        incident = await create_security_incident(
            SecurityIncidentCreate(
                title=(
                    f"Threat detected: "
                    f"{rule['name']}"
                ),
                description=
                    finding[
                        "summary"
                    ],
                severity=
                    rule[
                        "severity"
                    ],
                threat_finding_ids=[
                    str(
                        result["_id"]
                    )
                ],
                ci_keys=
                    ci_keys,
            ),
            actor_id=
                "security-detection",
        )

        incident_number = incident[
            "number"
        ]

        await q.update_one(pg, threat_findings, threat_findings.c.id == str(result["_id"]), set_={
                    "security_incident_number":
                        incident_number
                })

    return {
        "rule_key":
            rule[
                "key"
            ],
        "matched":
            len(
                matches
            ),
        "created":
            True,
        "finding_id":
            str(
                result["_id"]
            ),
        "security_incident_number":
            incident_number,
    }


async def evaluate_all_detection_rules():
    pg = await current_pg()
    rules = await q.find(pg, threat_detection_rules, threat_detection_rules.c.active == True, limit=5000)

    results = []

    for rule in rules:
        results.append(
            await evaluate_detection_rule(
                rule,
            )
        )

    return results

