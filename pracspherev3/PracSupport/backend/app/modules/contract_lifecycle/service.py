import hashlib
import html
import json
import os
import shutil
from datetime import UTC, datetime
from pathlib import Path

from app.db.base import is_object_id, object_id
from fastapi import HTTPException

from app.modules.devops.service import serialize
from app.modules.tenancy.scope import require_tenant
from app.db import query as q
from app.db.engine import current_pg
from app.db.compat import conds, order, match_of, update_args
from app.db.tables.commercial import service_contracts
from app.db.tables.contract_lifecycle import contract_amendments, contract_clause_versions, contract_document_links, contract_documents, cpq_coterm_quotes, cpq_ramp_schedules, generated_commercial_documents
from app.db.tables.advanced_cpq import commercial_quotes
from app.db.tables.commercial_rendering import contract_clauses


def _parse(value: str):
    result = datetime.fromisoformat(
        value.replace(
            "Z",
            "+00:00",
        )
    )

    if result.tzinfo is None:
        result = result.replace(
            tzinfo=UTC
        )

    return result.astimezone(
        UTC
    )


def _repository_root():
    path = Path(
        os.getenv(
            "PRACSUPPORT_CONTRACT_REPOSITORY_ROOT",
            "data/contracts/repository",
        )
    )

    path.mkdir(
        parents=True,
        exist_ok=True,
    )

    return path


def _generated_root():
    path = Path(
        os.getenv(
            "PRACSUPPORT_COMMERCIAL_DOCUMENT_ROOT",
            "data/contracts/generated",
        )
    )

    path.mkdir(
        parents=True,
        exist_ok=True,
    )

    return path


def _sha256(path: Path):
    digest = hashlib.sha256()

    with path.open(
        "rb"
    ) as handle:
        while True:
            chunk = handle.read(
                1024
                *
                1024
            )

            if not chunk:
                break

            digest.update(
                chunk
            )

    return digest.hexdigest()


async def create_amendment(payload, actor_id: str):
    pg = await current_pg()
    if not is_object_id(
        payload.contract_id
    ):
        raise HTTPException(
            status_code=404,
            detail="Contract not found",
        )

    contract = await q.get(pg, service_contracts, *conds(service_contracts, {
            "_id":
                object_id(
                    payload.contract_id
                )
        }))

    if contract is None:
        raise HTTPException(
            status_code=404,
            detail="Contract not found",
        )

    now = datetime.now(UTC)

    result = await q.insert(pg, contract_amendments, {
            **payload.model_dump(),
            "effective_date":
                _parse(
                    payload.effective_date
                ),
            "state": (
                "pending_approval"
                if payload.approval_required
                else "approved"
            ),
            "created_by":
                actor_id,
            "created_at":
                now,
            "updated_at":
                now,
        })

    return serialize(
        await q.get(pg, contract_amendments, *conds(contract_amendments, {
                "_id":
                    result["_id"]
            }))
    ) or {}


async def create_ramp_schedule(payload, actor_id: str):
    pg = await current_pg()
    if not is_object_id(
        payload.quote_id
    ):
        raise HTTPException(
            status_code=404,
            detail="Quote not found",
        )

    quote = await q.get(pg, commercial_quotes, *conds(commercial_quotes, {
            "_id":
                object_id(
                    payload.quote_id
                )
        }))

    if quote is None:
        raise HTTPException(
            status_code=404,
            detail="Quote not found",
        )

    periods = []

    for sequence, period in enumerate(
        payload.periods,
        start=1,
    ):
        starts_at = _parse(
            str(
                period[
                    "starts_at"
                ]
            )
        )

        ends_at = _parse(
            str(
                period[
                    "ends_at"
                ]
            )
        )

        if ends_at <= starts_at:
            raise ValueError(
                "Ramp schedule period end must be after start"
            )

        periods.append(
            {
                "sequence":
                    sequence,
                "starts_at":
                    starts_at,
                "ends_at":
                    ends_at,
                "quantity":
                    float(
                        period.get(
                            "quantity",
                            1,
                        )
                    ),
                "unit_price":
                    float(
                        period.get(
                            "unit_price",
                            0,
                        )
                    ),
                "amount":
                    float(
                        period.get(
                            "amount",
                            (
                                float(
                                    period.get(
                                        "quantity",
                                        1,
                                    )
                                )
                                *
                                float(
                                    period.get(
                                        "unit_price",
                                        0,
                                    )
                                )
                            ),
                        )
                    ),
            }
        )

    now = datetime.now(UTC)

    result = await q.insert(pg, cpq_ramp_schedules, {
            "quote_id":
                payload.quote_id,
            "periods":
                periods,
            "total_amount":
                sum(
                    item[
                        "amount"
                    ]
                    for item in periods
                ),
            "created_by":
                actor_id,
            "created_at":
                now,
            "updated_at":
                now,
        })

    return serialize(
        await q.get(pg, cpq_ramp_schedules, *conds(cpq_ramp_schedules, {
                "_id":
                    result["_id"]
            }))
    ) or {}


async def create_coterm_quote(payload, actor_id: str):
    pg = await current_pg()
    target = _parse(
        payload.target_end_date
    )

    contracts = []

    for contract_id in payload.contract_ids:
        if not is_object_id(
            contract_id
        ):
            continue

        contract = await q.get(pg, service_contracts, *conds(service_contracts, {
                "_id":
                    object_id(
                        contract_id
                    ),
                "customer_organization_id":
                    payload.customer_organization_id,
            }))

        if contract:
            contracts.append(
                contract
            )

    if not contracts:
        raise ValueError(
            "No matching contracts found for co-term quote"
        )

    total_delta = 0.0
    rows = []

    for contract in contracts:
        current_end = contract.get(
            "end_date"
        )

        if isinstance(
            current_end,
            str,
        ):
            current_end = _parse(
                current_end
            )

        if not isinstance(
            current_end,
            datetime,
        ):
            continue

        if current_end.tzinfo is None:
            current_end = current_end.replace(
                tzinfo=UTC
            )

        day_delta = (
            target
            -
            current_end
        ).days

        monthly = float(
            contract.get(
                "monthly_value",
                0,
            )
            or 0
        )

        amount_delta = (
            monthly
            *
            day_delta
            /
            30.4375
        )

        total_delta += amount_delta

        rows.append(
            {
                "contract_id":
                    str(
                        contract[
                            "_id"
                        ]
                    ),
                "current_end_date":
                    current_end,
                "target_end_date":
                    target,
                "day_delta":
                    day_delta,
                "amount_delta":
                    amount_delta,
            }
        )

    now = datetime.now(UTC)

    result = await q.insert(pg, cpq_coterm_quotes, {
            "customer_organization_id":
                payload.customer_organization_id,
            "contract_ids":
                payload.contract_ids,
            "target_end_date":
                target,
            "currency":
                payload.currency.upper(),
            "lines":
                rows,
            "total_adjustment":
                total_delta,
            "state":
                "draft",
            "created_by":
                actor_id,
            "created_at":
                now,
            "updated_at":
                now,
        })

    return serialize(
        await q.get(pg, cpq_coterm_quotes, *conds(cpq_coterm_quotes, {
                "_id":
                    result["_id"]
            }))
    ) or {}


async def upsert_clause(payload, actor_id: str):
    pg = await current_pg()
    now = datetime.now(UTC)
    key = payload.key.upper()

    current = await q.get(pg, contract_clauses, *conds(contract_clauses, {
            "key":
                key
        }))

    version_number = (
        int(
            current.get(
                "version_number",
                0,
            )
        )
        +
        1
        if current
        else 1
    )

    await q.upsert(pg, contract_clauses, match=match_of({
            "key":
                key
        }), **update_args(contract_clauses, {
            "$set": {
                "title":
                    payload.title,
                "category":
                    payload.category,
                "body":
                    payload.body,
                "jurisdiction":
                    payload.jurisdiction,
                "active":
                    payload.active,
                "version_number":
                    version_number,
                "updated_by":
                    actor_id,
                "updated_at":
                    now,
            },
            "$setOnInsert": {
                "key":
                    key,
                "created_by":
                    actor_id,
                "created_at":
                    now,
            },
        }))

    await q.insert(pg, contract_clause_versions, {
            "clause_key":
                key,
            "version_number":
                version_number,
            "title":
                payload.title,
            "category":
                payload.category,
            "body":
                payload.body,
            "jurisdiction":
                payload.jurisdiction,
            "created_by":
                actor_id,
            "created_at":
                now,
        })

    return serialize(
        await q.get(pg, contract_clauses, *conds(contract_clauses, {
                "key":
                    key
            }))
    ) or {}


async def create_document(payload, actor_id: str):
    pg = await current_pg()
    principal = require_tenant()
    now = datetime.now(UTC)

    stored_path = None
    sha256 = None

    if payload.source_path:
        source = Path(
            payload.source_path
        )

        if not source.exists() or not source.is_file():
            raise HTTPException(
                status_code=404,
                detail="Contract source file not found",
            )

        directory = (
            _repository_root()
            /
            principal.tenant_key
        )

        directory.mkdir(
            parents=True,
            exist_ok=True,
        )

        destination = (
            directory
            /
            (
                datetime.now(UTC).strftime(
                    "%Y%m%d%H%M%S"
                )
                +
                "-"
                +
                source.name
            )
        )

        shutil.copy2(
            source,
            destination,
        )

        stored_path = str(
            destination
        )

        sha256 = _sha256(
            destination
        )

    result = await q.insert(pg, contract_documents, {
            "contract_id":
                payload.contract_id,
            "customer_organization_id":
                payload.customer_organization_id,
            "title":
                payload.title,
            "document_type":
                payload.document_type,
            "stored_path":
                stored_path,
            "sha256":
                sha256,
            "clause_keys": [
                key.upper()
                for key in payload.clause_keys
            ],
            "state":
                "active",
            "created_by":
                actor_id,
            "created_at":
                now,
            "updated_at":
                now,
        })

    document_id = str(
        result["_id"]
    )

    for clause_key in payload.clause_keys:
        await q.insert(pg, contract_document_links, {
                "document_id":
                    document_id,
                "clause_key":
                    clause_key.upper(),
                "created_at":
                    now,
            })

    return serialize(
        await q.get(pg, contract_documents, *conds(contract_documents, {
                "_id":
                    result["_id"]
            }))
    ) or {}


def _html_table(rows: list[tuple[str, str]]):
    return (
        "<table>"
        +
        "".join(
            (
                "<tr><th>"
                +
                html.escape(
                    key
                )
                +
                "</th><td>"
                +
                html.escape(
                    value
                )
                +
                "</td></tr>"
            )
            for key, value in rows
        )
        +
        "</table>"
    )


async def generate_document(payload, actor_id: str):
    pg = await current_pg()
    principal = require_tenant()

    if not is_object_id(
        payload.source_id
    ):
        raise HTTPException(
            status_code=404,
            detail="Commercial source record not found",
        )

    source_id = object_id(
        payload.source_id
    )

    if payload.source_type == "quote":
        source = await q.get(pg, commercial_quotes, *conds(commercial_quotes, {
                "_id": source_id,
            }))
    elif payload.source_type == "contract":
        source = await q.get(pg, service_contracts, *conds(service_contracts, {"_id": source_id}))
    else:
        source = await q.get(pg, contract_amendments, *conds(contract_amendments, {"_id": source_id}))

    if source is None:
        raise HTTPException(
            status_code=404,
            detail="Commercial source record not found",
        )

    clauses = []

    if payload.clause_keys:
        clauses = await q.find(pg, contract_clauses, *conds(contract_clauses, {
                "key": {
                    "$in": [
                        key.upper()
                        for key in payload.clause_keys
                    ]
                },
                "active":
                    True,
            }), order_by=order(contract_clauses, [("key", 1)]), limit=1000)

    title = (
        payload.title
        or
        (
            payload.source_type.title()
            +
            " Document"
        )
    )

    rows = [
        (
            "Source Type",
            payload.source_type,
        ),
        (
            "Source ID",
            payload.source_id,
        ),
        (
            "Customer",
            str(
                source.get(
                    "customer_organization_id",
                    "",
                )
            ),
        ),
        (
            "Currency",
            str(
                source.get(
                    "currency",
                    "",
                )
            ),
        ),
        (
            "Total Amount",
            str(
                source.get(
                    "total_amount",
                    source.get(
                        "contract_value",
                        "",
                    ),
                )
            ),
        ),
        (
            "State",
            str(
                source.get(
                    "state",
                    source.get(
                        "status",
                        "",
                    ),
                )
            ),
        ),
    ]

    clause_html = "".join(
        (
            "<section><h2>"
            +
            html.escape(
                str(
                    clause.get(
                        "title",
                        clause[
                            "key"
                        ],
                    )
                )
            )
            +
            "</h2><div>"
            +
            html.escape(
                str(
                    clause.get(
                        "body",
                        ""
                    )
                )
            ).replace(
                "\n",
                "<br/>",
            )
            +
            "</div></section>"
        )
        for clause in clauses
    )

    document = (
        "<!doctype html><html><head><meta charset='utf-8'/>"
        "<title>"
        +
        html.escape(
            title
        )
        +
        "</title>"
        "<style>"
        "body{font-family:Arial,sans-serif;margin:40px;color:#111}"
        "table{border-collapse:collapse;width:100%;margin:20px 0}"
        "th,td{border:1px solid #ccc;padding:8px;text-align:left}"
        "section{margin-top:28px}"
        "</style></head><body><h1>"
        +
        html.escape(
            title
        )
        +
        "</h1>"
        +
        _html_table(
            rows
        )
        +
        clause_html
        +
        "</body></html>"
    )

    directory = (
        _generated_root()
        /
        principal.tenant_key
    )

    directory.mkdir(
        parents=True,
        exist_ok=True,
    )

    filename = (
        payload.source_type
        +
        "-"
        +
        payload.source_id
        +
        "-"
        +
        datetime.now(UTC).strftime(
            "%Y%m%d%H%M%S"
        )
        +
        ".html"
    )

    path = (
        directory
        /
        filename
    )

    path.write_text(
        document,
        encoding="utf-8",
    )

    now = datetime.now(UTC)

    result = await q.insert(pg, generated_commercial_documents, {
            "source_type":
                payload.source_type,
            "source_id":
                payload.source_id,
            "title":
                title,
            "file_path":
                str(
                    path
                ),
            "sha256":
                _sha256(
                    path
                ),
            "clause_keys": [
                clause[
                    "key"
                ]
                for clause in clauses
            ],
            "created_by":
                actor_id,
            "created_at":
                now,
        })

    return serialize(
        await q.get(pg, generated_commercial_documents, *conds(generated_commercial_documents, {
                "_id":
                    result["_id"]
            }))
    ) or {}

