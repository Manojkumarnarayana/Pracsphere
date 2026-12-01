import hashlib
import math
import re
from datetime import UTC, datetime
from typing import Any

from fastapi import HTTPException

from app.modules.devops.service import serialize
from app.modules.global_search.service import global_search
from app.modules.platform_automation.service import create_workflow_execution
from sqlalchemy.exc import IntegrityError
from app.db import query as q
from app.db.compat import dict_conds
from app.db.engine import current_pg
from app.db.tables.ai_advanced import ai_action_plans, ai_advanced_counters, ai_memory_items, ai_rag_chunks, ai_tool_definitions, ai_vector_chunks, platform_events


VECTOR_DIMENSIONS = 256


def _tokens(value: str):
    return [
        token
        for token in re.split(r"[^a-zA-Z0-9_-]+", value.lower())
        if len(token) >= 2
    ]


def embed_text(value: str):
    vector = [0.0] * VECTOR_DIMENSIONS

    for token in _tokens(value):
        digest = hashlib.sha256(token.encode("utf-8")).digest()
        index = int.from_bytes(digest[:4], "big") % VECTOR_DIMENSIONS
        sign = 1.0 if digest[4] % 2 == 0 else -1.0
        vector[index] += sign

    magnitude = math.sqrt(sum(component * component for component in vector))

    if magnitude > 0:
        vector = [component / magnitude for component in vector]

    return vector


def cosine_similarity(left: list[float], right: list[float]):
    if not left or not right or len(left) != len(right):
        return 0.0

    return sum(a * b for a, b in zip(left, right))


async def rebuild_vector_index():
    pg = await current_pg()
    chunks = await q.find(pg, ai_rag_chunks, limit=50000)
    now = datetime.now(UTC)
    seen = []

    for chunk in chunks:
        chunk_key = chunk["chunk_key"]
        text = str(chunk.get("title", "")) + "\n" + str(chunk.get("content", ""))

        await q.upsert(pg, ai_vector_chunks, match={"chunk_key": chunk_key}, set_={
                    "source": chunk.get("source"),
                    "source_key": chunk.get("source_key"),
                    "title": chunk.get("title"),
                    "content": chunk.get("content", ""),
                    "vector": embed_text(text),
                    "dimensions": VECTOR_DIMENSIONS,
                    "updated_at": now,
                }, set_on_insert={
                    "chunk_key": chunk_key,
                    "created_at": now,
                })

        seen.append(chunk_key)

    await q.delete(pg, ai_vector_chunks, *dict_conds(ai_vector_chunks, {"chunk_key": {"$nin": seen}}))

    return len(seen)


async def semantic_search(
    *,
    query: str,
    sources: list[str] | None,
    limit: int,
):
    pg = await current_pg()
    query_vector = embed_text(query)
    filter_query: dict[str, Any] = {}

    if sources:
        filter_query["source"] = {"$in": sources}

    documents = await q.find(pg, ai_vector_chunks, *dict_conds(ai_vector_chunks, filter_query), limit=5000)
    ranked = []

    for document in documents:
        score = cosine_similarity(query_vector, document.get("vector", []))

        if score > 0:
            ranked.append((score, document))

    ranked.sort(key=lambda item: (-item[0], item[1].get("title", "")))

    return [
        {
            "source": document.get("source"),
            "key": document.get("source_key"),
            "title": document.get("title"),
            "content": document.get("content", "")[:6000],
            "score": round(float(score), 4),
        }
        for score, document in ranked[:limit]
    ]


async def create_memory(
    payload,
    *,
    actor_id: str,
    user_organization_id: str | None,
):
    pg = await current_pg()
    organization_id = payload.organization_id

    if payload.scope_type == "organization" and not organization_id:
        organization_id = user_organization_id

    if payload.scope_type == "organization" and not organization_id:
        raise HTTPException(
            status_code=400,
            detail="organization_id is required for organization memory",
        )

    now = datetime.now(UTC)
    document = {
        **payload.model_dump(),
        "organization_id": organization_id,
        "user_id": actor_id if payload.scope_type == "user" else None,
        "vector": embed_text(payload.content),
        "created_by": actor_id,
        "created_at": now,
        "updated_at": now,
    }

    result = await q.insert(pg, ai_memory_items, document)
    return serialize(await q.get_by_id(pg, ai_memory_items, result["_id"])) or {}


async def list_memory(
    *,
    actor_id: str,
    organization_id: str | None,
):
    pg = await current_pg()
    clauses = [
        {
            "scope_type": "user",
            "user_id": actor_id,
            "active": True,
        }
    ]

    if organization_id:
        clauses.append(
            {
                "scope_type": "organization",
                "organization_id": organization_id,
                "active": True,
            }
        )

    documents = await q.find(pg, ai_memory_items, *dict_conds(ai_memory_items, {"$or": clauses}), order_by=[ai_memory_items.c.importance.desc(), ai_memory_items.c.updated_at.desc()], limit=10000)

    return [serialize(document) or {} for document in documents]


async def _next_number(key: str, prefix: str):
    pg = await current_pg()
    counter = await q.upsert(pg, ai_advanced_counters, match={"key": key}, inc={"sequence": 1}, set_on_insert={"key": key})

    return prefix + str(int(counter["sequence"])).zfill(7)


async def list_tools():
    pg = await current_pg()
    documents = await q.find(pg, ai_tool_definitions, ai_tool_definitions.c.active == True, order_by=ai_tool_definitions.c.name.asc(), limit=10000)

    return [serialize(document) or {} for document in documents]


async def create_tool(payload, actor_id: str):
    pg = await current_pg()
    now = datetime.now(UTC)
    document = {
        **payload.model_dump(),
        "allowed_role_keys": [value.lower() for value in payload.allowed_role_keys],
        "created_by": actor_id,
        "created_at": now,
        "updated_at": now,
    }

    try:
        # savepoint: a duplicate key must not abort the request's unit of work
        async with pg.begin_nested():
            result = await q.insert(pg, ai_tool_definitions, document)
    except IntegrityError as exc:
        raise HTTPException(status_code=409, detail="Tool key already exists") from exc

    return serialize(await q.get_by_id(pg, ai_tool_definitions, result["_id"])) or {}


async def create_action_plan(payload, *, actor_id: str):
    pg = await current_pg()
    tools = await list_tools()
    requested = {value.upper() for value in payload.requested_tools}

    if requested:
        tools = [tool for tool in tools if tool["key"] in requested]

    objective_lower = payload.objective.lower()
    selected = []

    for tool in tools:
        haystack = (
            tool["name"]
            + " "
            + str(tool.get("description", ""))
            + " "
            + tool["key"]
        ).lower()

        if any(token in haystack for token in _tokens(objective_lower)):
            selected.append(tool)

    if not selected:
        selected = [
            tool
            for tool in tools
            if tool.get("risk_level") == "read_only"
        ][:3]

    steps = []

    for index, tool in enumerate(selected):
        steps.append(
            {
                "sequence": index + 1,
                "tool_key": tool["key"],
                "name": tool["name"],
                "risk_level": tool["risk_level"],
                "approval_required": bool(tool.get("approval_required", False)),
                "input": dict(payload.context),
                "state": "planned",
                "result": None,
                "error": None,
            }
        )

    requires_approval = any(
        step["approval_required"] or step["risk_level"] in {"medium", "high"}
        for step in steps
    )

    number = await _next_number("action_plan", "AIPLAN")
    now = datetime.now(UTC)

    document = {
        "number": number,
        "objective": payload.objective,
        "context": payload.context,
        "model_key": payload.model_key,
        "steps": steps,
        "requires_approval": requires_approval,
        "state": "pending_approval" if requires_approval else "approved",
        "approval": None,
        "created_by": actor_id,
        "created_at": now,
        "updated_at": now,
    }

    result = await q.insert(pg, ai_action_plans, document)
    return serialize(await q.get_by_id(pg, ai_action_plans, result["_id"])) or {}


async def list_action_plans():
    pg = await current_pg()
    documents = await q.find(pg, ai_action_plans, order_by=ai_action_plans.c.created_at.desc(), limit=10000)
    return [serialize(document) or {} for document in documents]


async def decide_action_plan(*, number: str, payload, actor_id: str):
    pg = await current_pg()
    plan = await q.get(pg, ai_action_plans, ai_action_plans.c.number == number, ai_action_plans.c.state == "pending_approval")

    if not plan:
        raise HTTPException(status_code=404, detail="Pending AI action plan not found")

    now = datetime.now(UTC)
    state = "approved" if payload.decision == "approved" else "rejected"

    await q.update_one(pg, ai_action_plans, ai_action_plans.c.id == str(plan["_id"]), set_={
                "state": state,
                "approval": {
                    "decision": payload.decision,
                    "notes": payload.notes,
                    "actor_id": actor_id,
                    "decided_at": now,
                },
                "updated_at": now,
            })

    return serialize(await q.get_by_id(pg, ai_action_plans, plan["_id"])) or {}


async def _execute_tool(*, tool: dict, input_data: dict, actor_id: str):
    pg = await current_pg()
    handler = tool["handler_key"]

    if handler == "search.global":
        query = str(input_data.get("query") or input_data.get("objective") or "")
        return {"items": await global_search(query, 20)}

    if handler == "search.semantic":
        query = str(input_data.get("query") or input_data.get("objective") or "")
        return {
            "items": await semantic_search(
                query=query,
                sources=None,
                limit=12,
            )
        }

    if handler == "workflow.start":
        workflow_key = str(input_data.get("workflow_key", "")).upper()

        if not workflow_key:
            raise RuntimeError("workflow_key is required")

        execution = await create_workflow_execution(
            workflow_key=workflow_key,
            context=dict(input_data.get("context", {})),
            trigger_type="ai_action_plan",
            trigger_reference=input_data.get("plan_number"),
            actor_id=actor_id,
        )

        return {"workflow_execution": execution}

    if handler == "event.emit":
        event_name = str(input_data.get("event_name", ""))

        if not event_name:
            raise RuntimeError("event_name is required")

        now = datetime.now(UTC)
        result = await q.insert(pg, platform_events, {
                "event_name": event_name,
                "event_type": event_name,
                "source": "ai_action_plan",
                "payload": dict(input_data.get("payload", {})),
                "actor_id": actor_id,
                "created_at": now,
                "observed_at": now,
            })

        return {"event_id": str(result["_id"])}

    raise RuntimeError(f"Unsupported safe tool handler: {handler}")


async def execute_action_plan(plan: dict):
    pg = await current_pg()
    claimed = await q.update_one(pg, ai_action_plans, ai_action_plans.c.id == str(plan["_id"]), ai_action_plans.c.state == "approved", set_={"state": "executing", "updated_at": datetime.now(UTC)})

    if not claimed:
        return None

    steps = claimed.get("steps", [])

    for index, step in enumerate(steps):
        tool = await q.get(pg, ai_tool_definitions, ai_tool_definitions.c.key == step["tool_key"], ai_tool_definitions.c.active == True)

        if not tool:
            steps[index]["state"] = "failed"
            steps[index]["error"] = f"Tool unavailable: {step['tool_key']}"
            await q.update_one(pg, ai_action_plans, ai_action_plans.c.id == str(claimed["_id"]), set_={"steps": steps, "state": "failed", "updated_at": datetime.now(UTC)})
            return {"state": "failed"}

        try:
            input_data = dict(step.get("input", {}))
            input_data.setdefault("objective", claimed.get("objective"))
            input_data.setdefault("plan_number", claimed["number"])

            result = await _execute_tool(
                tool=tool,
                input_data=input_data,
                actor_id=claimed["created_by"],
            )

            steps[index]["state"] = "succeeded"
            steps[index]["result"] = result

        except Exception as exc:
            steps[index]["state"] = "failed"
            steps[index]["error"] = str(exc)
            await q.update_one(pg, ai_action_plans, ai_action_plans.c.id == str(claimed["_id"]), set_={"steps": steps, "state": "failed", "updated_at": datetime.now(UTC)})
            return {"state": "failed", "error": str(exc)}

    await q.update_one(pg, ai_action_plans, ai_action_plans.c.id == str(claimed["_id"]), set_={
                "steps": steps,
                "state": "completed",
                "completed_at": datetime.now(UTC),
                "updated_at": datetime.now(UTC),
            })

    return {"state": "completed"}



