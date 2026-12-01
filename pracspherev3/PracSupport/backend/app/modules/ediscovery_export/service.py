import hashlib
import json
import zipfile
from datetime import UTC, datetime
from pathlib import Path

from fastapi import HTTPException

from app.modules.legal_discovery.service import ediscovery_search
from app.modules.tenancy.scope import require_tenant
from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.ediscovery_export import chain_of_custody_events, ediscovery_export_jobs, legal_matters


def _normalize_for_custody_hash(value):

    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(
                tzinfo=UTC
            )
        else:
            value = value.astimezone(
                UTC
            )

        value = value.replace(
            microsecond=(
                value.microsecond
                //
                1000
            )
            *
            1000
        )

        return (
            value.strftime(
                "%Y-%m-%dT%H:%M:%S."
            )
            +
            f"{value.microsecond // 1000:03d}"
            +
            "Z"
        )

    if isinstance(
        value,
        dict,
    ):
        return {
            str(
                key
            ):
                _normalize_for_custody_hash(
                    item
                )
            for key, item in value.items()
        }

    if isinstance(
        value,
        (
            list,
            tuple,
        ),
    ):
        return [
            _normalize_for_custody_hash(
                item
            )
            for item in value
        ]

    return value


async def custody_event(
    matter_key: str,
    event_type: str,
    payload: dict,
    actor_id: str | None,
):
    pg = await current_pg()
    previous = await q.get(pg, chain_of_custody_events, chain_of_custody_events.c.matter_key == matter_key, order_by=chain_of_custody_events.c.sequence.desc().nulls_last())

    sequence = int(previous.get("sequence", 0)) + 1 if previous else 1
    previous_hash = previous.get("event_hash") if previous else "GENESIS"
    now = datetime.now(UTC)

    body = {
        "matter_key": matter_key,
        "sequence": sequence,
        "event_type": event_type,
        "payload": payload,
        "actor_id": actor_id,
        "created_at": now,
        "previous_hash": previous_hash,
    }

    event_hash = hashlib.sha256(
        json.dumps(
            _normalize_for_custody_hash(
                body
            ),
            sort_keys=True,
            separators=(",", ":"),
            default=str,
        ).encode("utf-8")
    ).hexdigest()

    await q.insert(pg, chain_of_custody_events, {
            **body,
            "created_at": now,
            "event_hash": event_hash,
        })


async def create_export_job(payload, actor_id: str):
    pg = await current_pg()
    matter = await q.get(pg, legal_matters, legal_matters.c.key == payload.matter_key.upper(), legal_matters.c.active == True)

    if matter is None:
        raise HTTPException(status_code=404, detail="Legal matter missing")

    now = datetime.now(UTC)

    result = await q.insert(pg, ediscovery_export_jobs, {
            "matter_key": payload.matter_key.upper(),
            "query": payload.query,
            "sources": payload.sources,
            "format": payload.format,
            "state": "queued",
            "created_by": actor_id,
            "created_at": now,
            "updated_at": now,
        })

    job_id = str(result["_id"])

    await custody_event(
        payload.matter_key.upper(),
        "ediscovery.export.queued",
        {
            "job_id": job_id,
            "query": payload.query,
        },
        actor_id,
    )

    item = await q.get(pg, ediscovery_export_jobs, ediscovery_export_jobs.c.id == str(result["_id"]))

    return {
        **{
            key: value
            for key, value in item.items()
            if key != "_id"
        },
        "id": job_id,
    }


async def execute_export(job: dict, root: Path):
    pg = await current_pg()
    principal = require_tenant()

    results = await ediscovery_search(
        query=job["query"],
        sources=job.get("sources") or None,
        limit=10000,
    )

    directory = (
        root
        /
        "data"
        /
        "ediscovery"
        /
        principal.tenant_key
        /
        job["matter_key"]
    )

    directory.mkdir(parents=True, exist_ok=True)

    export_id = str(job["_id"])
    data_path = directory / f"{export_id}.json"

    data_path.write_text(
        json.dumps(
            results,
            ensure_ascii=False,
            indent=2,
            default=str,
        ),
        encoding="utf-8",
    )

    data_hash = hashlib.sha256(data_path.read_bytes()).hexdigest()

    custody = await q.find(pg, chain_of_custody_events, chain_of_custody_events.c.matter_key == job["matter_key"], order_by=chain_of_custody_events.c.sequence.asc().nulls_first(), limit=100000)

    custody_rows = [
        {
            **{
                key: value
                for key, value in event.items()
                if key != "_id"
            },
            "id": str(event["_id"]),
        }
        for event in custody
    ]

    custody_path = directory / f"{export_id}.custody.json"
    custody_path.write_text(
        json.dumps(
            custody_rows,
            ensure_ascii=False,
            indent=2,
            default=str,
        ),
        encoding="utf-8",
    )

    manifest = {
        "export_id": export_id,
        "matter_key": job["matter_key"],
        "tenant_key": principal.tenant_key,
        "query": job["query"],
        "record_count": len(results),
        "data_sha256": data_hash,
        "created_at": datetime.now(UTC).isoformat(),
    }

    manifest_path = directory / f"{export_id}.manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    package_path = directory / f"{export_id}.zip"

    with zipfile.ZipFile(
        package_path,
        "w",
        compression=zipfile.ZIP_DEFLATED,
    ) as archive:
        archive.write(data_path, arcname=data_path.name)
        archive.write(custody_path, arcname=custody_path.name)
        archive.write(manifest_path, arcname=manifest_path.name)

    package_hash = hashlib.sha256(package_path.read_bytes()).hexdigest()
    now = datetime.now(UTC)

    await q.update_one(pg, ediscovery_export_jobs, ediscovery_export_jobs.c.id == str(job["_id"]), set_={
                "state": "completed",
                "record_count": len(results),
                "data_sha256": data_hash,
                "package_sha256": package_hash,
                "package_path": str(package_path),
                "completed_at": now,
                "updated_at": now,
            })

    await custody_event(
        job["matter_key"],
        "ediscovery.export.completed",
        {
            "job_id": export_id,
            "record_count": len(results),
            "package_sha256": package_hash,
        },
        job.get("created_by"),
    )

    return {
        "package_path": str(package_path),
        "package_sha256": package_hash,
        "record_count": len(results),
    }

