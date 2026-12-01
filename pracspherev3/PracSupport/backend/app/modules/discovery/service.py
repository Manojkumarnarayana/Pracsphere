import asyncio
import ipaddress
import socket
from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError

from app.modules.devops.service import serialize
from app.modules.discovery.schema import (
    AssetInventoryCreate,
    DiscoverySourceCreate,
    NetworkDiscoveryJobCreate,
)
from app.modules.reconciliation.service import reconcile_inventory
from app.db import query as q
from app.db.engine import current_pg
from app.db.compat import conds, insert_unique, order, update_args
from app.db.tables.compliance import discovery_assets, software_inventory
from app.db.tables.discovery import discovery_inventory_snapshots, discovery_sources, network_discovery_jobs


async def create_source(
    payload: DiscoverySourceCreate,
    *,
    actor_id: str,
):
    pg = await current_pg()
    now = datetime.now(
        UTC
    )

    document = {
        **payload.model_dump(),
        "last_seen_at":
            None,
        "created_by":
            actor_id,
        "created_at":
            now,
        "updated_at":
            now,
    }

    try:
        result = await insert_unique(pg, discovery_sources, document)
    except IntegrityError as exc:
        raise HTTPException(
            status_code=409,
            detail="Discovery source key already exists",
        ) from exc

    return serialize(
        await q.get(pg, discovery_sources, *conds(discovery_sources, {
                "_id":
                    result["_id"]
            }))
    ) or {}


async def list_sources():
    pg = await current_pg()
    documents = await q.find(pg, discovery_sources, *conds(discovery_sources, {}), order_by=order(discovery_sources, [
            (
                "precedence",
                1,
            ),
            (
                "name",
                1,
            ),
        ]), limit=5000)

    return (
        [
            serialize(document) or {}
            for document in documents
        ],
        len(
            documents
        ),
    )


async def ingest_asset(
    payload: AssetInventoryCreate,
):
    pg = await current_pg()
    source = await q.get(pg, discovery_sources, *conds(discovery_sources, {
            "key":
                payload.source_key.upper(),
            "active":
                True,
        }))

    if source is None:
        raise HTTPException(
            status_code=404,
            detail="Active discovery source not found",
        )

    now = datetime.now(
        UTC
    )

    inventory = payload.model_dump()

    inventory[
        "source_key"
    ] = payload.source_key.upper()

    inventory[
        "observed_at"
    ] = payload.observed_at or now

    raw_document = {
        **inventory,
        "received_at":
            now,
    }

    raw_result = await q.insert(pg, discovery_inventory_snapshots, raw_document)

    ci, action = await reconcile_inventory(
        inventory,
    )

    asset_id = str(
        raw_result["_id"]
    )

    await q.upsert(
        pg, discovery_assets,
        match={
            "source_key":
                inventory[
                    "source_key"
                ],
            "external_id":
                inventory[
                    "external_id"
                ],
        },
        **{
            "set_": {
                **inventory,
                "asset_id":
                    asset_id,
                "ci_key":
                    ci[
                        "key"
                    ],
                "last_seen_at":
                    now,
                "updated_at":
                    now,
            },
            "set_on_insert": {
                "first_seen_at":
                    now,
                "created_at":
                    now,
            },
        },
    )

    await q.update_one(pg, discovery_sources, *conds(discovery_sources, {
            "_id":
                source[
                    "_id"
                ]
        }), **update_args(discovery_sources, {
            "$set": {
                "last_seen_at":
                    now,
                "updated_at":
                    now,
            }
        }))

    await q.delete(
        pg, software_inventory,
        software_inventory.c.ci_key == ci["key"],
        software_inventory.c.source_key == inventory["source_key"],
    )

    software_records = 0

    if payload.software:
        documents = []

        for item in payload.software:
            documents.append(
                {
                    "ci_key":
                        ci[
                            "key"
                        ],
                    "source_key":
                        inventory[
                            "source_key"
                        ],
                    **item.model_dump(),
                    "observed_at":
                        inventory[
                            "observed_at"
                        ],
                    "created_at":
                        now,
                }
            )

        if documents:
            await q.insert_many(pg, software_inventory, documents)

            software_records = len(
                documents
            )

    return {
        "asset_id":
            asset_id,
        "ci_key":
            ci[
                "key"
            ],
        "reconciliation_action":
            action,
        "software_records":
            software_records,
    }


async def list_assets(
    *,
    limit: int = 5000,
):
    pg = await current_pg()
    documents = await q.find(pg, discovery_assets, order_by=discovery_assets.c.last_seen_at.desc(), limit=limit)

    return (
        [
            serialize(document) or {}
            for document in documents
        ],
        len(
            documents
        ),
    )


async def create_network_job(
    payload: NetworkDiscoveryJobCreate,
    *,
    actor_id: str,
):
    pg = await current_pg()
    source = await q.get(pg, discovery_sources, *conds(discovery_sources, {
            "key":
                payload.source_key.upper()
        }))

    if source is None:
        raise HTTPException(
            status_code=404,
            detail="Discovery source not found",
        )

    for cidr in payload.cidrs:
        try:
            network = ipaddress.ip_network(
                cidr,
                strict=False,
            )
        except ValueError as exc:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Invalid CIDR: {cidr}"
                ),
            ) from exc

        if network.num_addresses > 4096:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"CIDR too large for native scanner: {cidr}"
                ),
            )

    now = datetime.now(
        UTC
    )

    document = {
        **payload.model_dump(),
        "source_key":
            payload.source_key.upper(),
        "last_run_at":
            None,
        "last_status":
            None,
        "last_error":
            None,
        "created_by":
            actor_id,
        "created_at":
            now,
        "updated_at":
            now,
    }

    try:
        result = await insert_unique(pg, network_discovery_jobs, document)
    except IntegrityError as exc:
        raise HTTPException(
            status_code=409,
            detail="Network discovery job key already exists",
        ) from exc

    return serialize(
        await q.get(pg, network_discovery_jobs, *conds(network_discovery_jobs, {
                "_id":
                    result["_id"]
            }))
    ) or {}


async def list_network_jobs():
    pg = await current_pg()
    documents = await q.find(pg, network_discovery_jobs, *conds(network_discovery_jobs, {}), order_by=order(network_discovery_jobs, [("name", 1)]), limit=5000)

    return (
        [
            serialize(document) or {}
            for document in documents
        ],
        len(
            documents
        ),
    )


async def _probe_port(
    host: str,
    port: int,
):
    def probe():
        sock = socket.socket(
            socket.AF_INET,
            socket.SOCK_STREAM,
        )

        sock.settimeout(
            0.35
        )

        try:
            return (
                sock.connect_ex(
                    (
                        host,
                        port,
                    )
                )
                ==
                0
            )
        finally:
            sock.close()

    return await asyncio.to_thread(
        probe
    )


async def run_network_job(
    job: dict,
):
    pg = await current_pg()
    now = datetime.now(
        UTC
    )

    found = 0

    try:
        for cidr in job.get(
            "cidrs",
            [],
        ):
            network = ipaddress.ip_network(
                cidr,
                strict=False,
            )

            for host in network.hosts():
                host_value = str(
                    host
                )

                open_ports = []

                for port in job.get(
                    "ports",
                    [],
                ):
                    if await _probe_port(
                        host_value,
                        int(
                            port
                        ),
                    ):
                        open_ports.append(
                            int(
                                port
                            )
                        )

                if not open_ports:
                    continue

                found += 1

                await ingest_asset(
                    AssetInventoryCreate(
                        source_key=
                            job[
                                "source_key"
                            ],
                        external_id=
                            host_value,
                        hostname=
                            host_value,
                        ip_addresses=[
                            host_value
                        ],
                        ci_class=
                            "server",
                        attributes={
                            "network.open_ports":
                                open_ports,
                            "network.discovery_job":
                                job[
                                    "key"
                                ],
                            "snmp.enabled":
                                bool(
                                    job.get(
                                        "enable_snmp",
                                        False,
                                    )
                                ),
                            "snmp.version":
                                job.get(
                                    "snmp_version"
                                ),
                            "snmp.credential_ref":
                                job.get(
                                    "snmp_credential_ref"
                                ),
                        },
                        observed_at=
                            now,
                    ),
                )

        await q.update_one(pg, network_discovery_jobs, *conds(network_discovery_jobs, {
                "_id":
                    job[
                        "_id"
                    ]
            }), **update_args(network_discovery_jobs, {
                "$set": {
                    "last_run_at":
                        now,
                    "last_status":
                        "success",
                    "last_error":
                        None,
                    "updated_at":
                        now,
                    "last_found_count":
                        found,
                }
            }))

        return {
            "job_key":
                job[
                    "key"
                ],
            "status":
                "success",
            "found":
                found,
        }

    except Exception as exc:
        await q.update_one(pg, network_discovery_jobs, *conds(network_discovery_jobs, {
                "_id":
                    job[
                        "_id"
                    ]
            }), **update_args(network_discovery_jobs, {
                "$set": {
                    "last_run_at":
                        now,
                    "last_status":
                        "failed",
                    "last_error":
                        str(
                            exc
                        )[
                            :2000
                        ],
                    "updated_at":
                        now,
                }
            }))

        return {
            "job_key":
                job[
                    "key"
                ],
            "status":
                "failed",
            "error":
                str(
                    exc
                ),
        }

