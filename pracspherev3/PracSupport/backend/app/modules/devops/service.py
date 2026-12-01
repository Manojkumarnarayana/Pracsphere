from datetime import UTC, datetime
from pathlib import Path
import re
import shutil
import subprocess
from typing import Any

from fastapi import HTTPException
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError

from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.devops import (
    branches,
    commits,
    devops_trace_edges,
    next_counter as devops_next_counter,
    pull_request_reviews,
    pull_requests,
    repositories,
)
from app.modules.delivery.service import get_work_item
from app.modules.devops.schema import (
    BranchCreate,
    CommitCreate,
    DeploymentCreate,
    DeploymentUpdate,
    EnvironmentCreate,
    PipelineCreate,
    PipelineJobCreate,
    PipelineRunCreate,
    PipelineRunUpdate,
    PullRequestCreate,
    PullRequestUpdate,
    RepositoryCreate,
    RepositoryUpdate,
    ReviewCreate,
)


WORK_ITEM_PATTERN = re.compile(
    r"\b[A-Z][A-Z0-9]{1,11}-\d+\b"
)

GIT_ROOT = (
    Path(__file__).resolve().parents[4]
    /
    "data"
    /
    "git"
)


def ensure_bare_git_repository(path: Path):
    git = shutil.which("git")

    if not git:
        return False

    if path.exists() and (path / "HEAD").exists():
        return True

    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    subprocess.run(
        [
            git,
            "init",
            "--bare",
            str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )

    return True


def serialize(document: dict[str, Any] | None):
    if document is None:
        return None

    result = dict(document)
    object_id = result.pop("_id", None)

    if object_id is not None:
        result["id"] = str(object_id)

    return result


def identifier_filter(
    table: Any,
    identifier: str,
    *,
    field: str,
):
    """SQL condition: the row whose `field` equals the identifier, or whose id is the identifier."""
    return or_(
        table.c[field] == identifier,
        table.c.id == str(identifier),
    )


async def next_counter(
    *,
    counter_key: str,
):
    return await devops_next_counter(
        await current_pg(),
        counter_key,
    )


async def valid_delivery_keys(
    keys: list[str],
):
    normalized = sorted(
        {
            key.upper()
            for key in keys
            if key
        }
    )

    if not normalized:
        return []

    from app.db.tables.delivery import delivery_items

    documents = await q.find(
        await current_pg(),
        delivery_items,
        delivery_items.c.key.in_(normalized),
        limit=len(normalized),
    )

    found = {
        document["key"]
        for document in documents
    }

    return [
        key
        for key in normalized
        if key in found
    ]


async def extract_delivery_keys(
    *,
    text_parts: list[str | None],
    explicit_keys: list[str] | None = None,
):
    discovered: set[str] = set(
        explicit_keys
        or
        []
    )

    for part in text_parts:
        if not part:
            continue

        for match in WORK_ITEM_PATTERN.findall(
            part.upper()
        ):
            discovered.add(
                match
            )

    return await valid_delivery_keys(
        list(discovered),
    )


async def emit(
    *,
    event_type: str,
    entity_type: str,
    entity_id: str,
    actor_id: str,
    payload: dict[str, Any] | None = None,
):
    """Inert (DB11.25 Option B).

    Every DevOps event used to be published onto the in-process bus,
    which has had ZERO subscribers since inception — the platform
    audit trail and direct notification calls are the authoritative
    side-effect paths. The dead publish was removed; this shim stays
    only so the ~30 generated call sites keep compiling until the
    generator-cleanup batch deletes them. Do not add new callers and
    do not resurrect the publish without a real subscriber.
    """

    del event_type, entity_type, entity_id, actor_id, payload


async def create_repository(
    payload: RepositoryCreate,
    *,
    actor_id: str,
):
    if payload.project_key:
        from app.db.tables.delivery import projects

        project = await q.get(
            await current_pg(),
            projects,
            projects.c.key == payload.project_key,
        )

        if project is None:
            raise HTTPException(
                status_code=400,
                detail="Delivery project not found",
            )

    pg = await current_pg()

    now = datetime.now(
        UTC
    )

    repository_path = (
        GIT_ROOT
        /
        f"{payload.key.lower()}.git"
    )

    local_path = str(
        repository_path
    )

    document = {
        **payload.model_dump(),
        "local_path":
            local_path,
        "active":
            True,
        "created_by":
            actor_id,
        "created_at":
            now,
        "updated_at":
            now,
    }

    try:
        async with pg.begin_nested():
            created = await q.insert(
                pg,
                repositories,
                document,
            )
    except IntegrityError as exc:
        raise HTTPException(
            status_code=409,
            detail="Repository key already exists",
        ) from exc

    branch = {
        "repository_key":
            payload.key,
        "name":
            payload.default_branch,
        "head_sha":
            None,
        "protected":
            True,
        "created_by":
            actor_id,
        "created_at":
            now,
        "updated_at":
            now,
    }

    await q.upsert(
        pg,
        branches,
        match={
            "repository_key":
                payload.key,
            "name":
                payload.default_branch,
        },
        set_on_insert=branch,
    )

    try:
        ensure_bare_git_repository(
            repository_path
        )
    except (
        OSError,
        subprocess.SubprocessError,
    ):
        pass

    await emit(
        event_type=
            "repository.created",
        entity_type=
            "repository",
        entity_id=
            payload.key,
        actor_id=
            actor_id,
        payload={
            "project_key":
                payload.project_key,
        },
    )

    return serialize(
        created
    ) or {}


async def list_repositories(
    *,
    project_key: str | None = None,
):
    pg = await current_pg()

    conditions = []

    if project_key:
        conditions.append(
            repositories.c.project_key == project_key
        )

    total = await q.count(
        pg,
        repositories,
        *conditions,
    )

    documents = await q.find(
        pg,
        repositories,
        *conditions,
        order_by=repositories.c.name.asc(),
        limit=1000,
    )

    return (
        [
            serialize(document) or {}
            for document in documents
        ],
        total,
    )


async def get_repository(
    identifier: str,
):
    document = await q.get(
        await current_pg(),
        repositories,
        identifier_filter(
            repositories,
            identifier,
            field="key",
        ),
    )

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Repository not found",
        )

    return serialize(
        document
    ) or {}


async def update_repository(
    identifier: str,
    payload: RepositoryUpdate,
):
    updates = payload.model_dump(
        exclude_unset=True
    )

    updates[
        "updated_at"
    ] = datetime.now(
        UTC
    )

    document = await q.update_one(
        await current_pg(),
        repositories,
        identifier_filter(
            repositories,
            identifier,
            field="key",
        ),
        set_=updates,
    )

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Repository not found",
        )

    return serialize(
        document
    ) or {}


async def list_branches(
    *,
    repository_key: str,
):
    await get_repository(
        repository_key,
    )

    pg = await current_pg()

    condition = branches.c.repository_key == repository_key

    total = await q.count(
        pg,
        branches,
        condition,
    )

    documents = await q.find(
        pg,
        branches,
        condition,
        order_by=branches.c.name.asc(),
        limit=1000,
    )

    return (
        [
            serialize(document) or {}
            for document in documents
        ],
        total,
    )


async def create_branch(
    *,
    repository_key: str,
    payload: BranchCreate,
    actor_id: str,
):
    await get_repository(
        repository_key,
    )

    pg = await current_pg()

    now = datetime.now(
        UTC
    )

    head_sha = payload.head_sha

    if (
        head_sha is None
        and
        payload.from_branch
    ):
        source = await q.get(
            pg,
            branches,
            branches.c.repository_key == repository_key,
            branches.c.name == payload.from_branch,
        )

        if source is None:
            raise HTTPException(
                status_code=400,
                detail="Source branch not found",
            )

        head_sha = source.get(
            "head_sha"
        )

    document = {
        "repository_key":
            repository_key,
        "name":
            payload.name,
        "head_sha":
            head_sha,
        "protected":
            payload.protected,
        "created_by":
            actor_id,
        "created_at":
            now,
        "updated_at":
            now,
    }

    try:
        async with pg.begin_nested():
            created = await q.insert(
                pg,
                branches,
                document,
            )
    except IntegrityError as exc:
        raise HTTPException(
            status_code=409,
            detail="Branch already exists",
        ) from exc

    await emit(
        event_type=
            "branch.created",
        entity_type=
            "branch",
        entity_id=
            f"{repository_key}:{payload.name}",
        actor_id=
            actor_id,
    )

    return serialize(
        created
    ) or {}


async def record_trace_edge(
    pg: Any,
    match: dict[str, Any],
    *,
    set_on_insert: dict[str, Any],
):
    """Insert a traceability edge once (an insert-if-missing upsert)."""
    await q.upsert(
        pg,
        devops_trace_edges,
        match=match,
        set_on_insert=set_on_insert,
    )


async def create_commit(
    *,
    repository_key: str,
    payload: CommitCreate,
    actor_id: str,
):
    await get_repository(
        repository_key,
    )

    pg = await current_pg()

    branch = await q.get(
        pg,
        branches,
        branches.c.repository_key == repository_key,
        branches.c.name == payload.branch_name,
    )

    if branch is None:
        raise HTTPException(
            status_code=400,
            detail="Branch not found",
        )

    delivery_keys = await extract_delivery_keys(
        text_parts=[
            payload.message,
        ],
        explicit_keys=
            payload.delivery_keys,
    )

    committed_at = (
        payload.committed_at
        or
        datetime.now(UTC)
    )

    document = {
        "repository_key":
            repository_key,
        "sha":
            payload.sha,
        "branch_name":
            payload.branch_name,
        "message":
            payload.message,
        "author_name":
            payload.author_name,
        "author_email":
            payload.author_email,
        "parent_shas":
            payload.parent_shas,
        "delivery_keys":
            delivery_keys,
        "committed_at":
            committed_at,
        "created_at":
            datetime.now(UTC),
        "ingested_by":
            actor_id,
    }

    try:
        async with pg.begin_nested():
            created = await q.insert(
                pg,
                commits,
                document,
            )
    except IntegrityError as exc:
        raise HTTPException(
            status_code=409,
            detail="Commit SHA already exists for this repository",
        ) from exc

    await q.update_one(
        pg,
        branches,
        branches.c.repository_key == repository_key,
        branches.c.name == payload.branch_name,
        set_={
            "head_sha":
                payload.sha,
            "updated_at":
                datetime.now(UTC),
        },
    )

    for delivery_key in delivery_keys:
        await record_trace_edge(
            pg,
            {
                "edge_type":
                    "work_item_commit",
                "delivery_key":
                    delivery_key,
                "repository_key":
                    repository_key,
                "commit_sha":
                    payload.sha,
            },
            set_on_insert={
                "created_at":
                    datetime.now(UTC),
            },
        )

    await emit(
        event_type=
            "commit.pushed",
        entity_type=
            "commit",
        entity_id=
            payload.sha,
        actor_id=
            actor_id,
        payload={
            "repository_key":
                repository_key,
            "branch_name":
                payload.branch_name,
            "delivery_keys":
                delivery_keys,
        },
    )

    return serialize(
        created
    ) or {}


async def list_commits(
    *,
    repository_key: str,
    branch_name: str | None = None,
    limit: int = 500,
):
    pg = await current_pg()

    conditions = [
        commits.c.repository_key == repository_key,
    ]

    if branch_name:
        conditions.append(
            commits.c.branch_name == branch_name
        )

    total = await q.count(
        pg,
        commits,
        *conditions,
    )

    documents = await q.find(
        pg,
        commits,
        *conditions,
        order_by=commits.c.committed_at.desc(),
        limit=limit,
    )

    return (
        [
            serialize(document) or {}
            for document in documents
        ],
        total,
    )


async def next_pull_request_number(
    *,
    repository_key: str,
):
    sequence = await next_counter(
        counter_key=
            f"pr:{repository_key}",
    )

    return (
        sequence,
        f"{repository_key}-PR-{sequence}",
    )


async def create_pull_request(
    *,
    repository_key: str,
    payload: PullRequestCreate,
    actor_id: str,
):
    await get_repository(
        repository_key,
    )

    pg = await current_pg()

    found_branches = await q.find(
        pg,
        branches,
        branches.c.repository_key == repository_key,
        branches.c.name.in_([
            payload.source_branch,
            payload.target_branch,
        ]),
        limit=2,
    )

    branch_names = {
        branch["name"]
        for branch in found_branches
    }

    if payload.source_branch not in branch_names:
        raise HTTPException(
            status_code=400,
            detail="Source branch not found",
        )

    if payload.target_branch not in branch_names:
        raise HTTPException(
            status_code=400,
            detail="Target branch not found",
        )

    found_commits = await q.find(
        pg,
        commits,
        commits.c.repository_key == repository_key,
        commits.c.sha.in_(payload.commit_shas),
        limit=max(
            1,
            len(payload.commit_shas),
        ),
    )

    commit_delivery_keys: set[str] = set()

    for commit in found_commits:
        commit_delivery_keys.update(
            commit.get(
                "delivery_keys"
            )
            or
            []
        )

    delivery_keys = await extract_delivery_keys(
        text_parts=[
            payload.title,
            payload.description,
        ],
        explicit_keys=
            list(
                commit_delivery_keys
                |
                set(
                    payload.delivery_keys
                )
            ),
    )

    sequence, number = await next_pull_request_number(
        repository_key=
            repository_key,
    )

    now = datetime.now(
        UTC
    )

    document = {
        "number":
            number,
        "sequence":
            sequence,
        "repository_key":
            repository_key,
        "title":
            payload.title,
        "description":
            payload.description,
        "source_branch":
            payload.source_branch,
        "target_branch":
            payload.target_branch,
        "state":
            "open",
        "commit_shas":
            payload.commit_shas,
        "delivery_keys":
            delivery_keys,
        "author_user_id":
            actor_id,
        "merged_by_user_id":
            None,
        "created_at":
            now,
        "updated_at":
            now,
        "merged_at":
            None,
    }

    created = await q.insert(
        pg,
        pull_requests,
        document,
    )

    for delivery_key in delivery_keys:
        await record_trace_edge(
            pg,
            {
                "edge_type":
                    "work_item_pull_request",
                "delivery_key":
                    delivery_key,
                "pull_request_number":
                    number,
            },
            set_on_insert={
                "repository_key":
                    repository_key,
                "created_at":
                    now,
            },
        )

    await emit(
        event_type=
            "pull_request.opened",
        entity_type=
            "pull_request",
        entity_id=
            number,
        actor_id=
            actor_id,
        payload={
            "repository_key":
                repository_key,
            "delivery_keys":
                delivery_keys,
        },
    )

    return serialize(
        created
    ) or {}


async def list_pull_requests(
    *,
    repository_key: str | None = None,
    state: str | None = None,
):
    pg = await current_pg()

    conditions = []

    if repository_key:
        conditions.append(
            pull_requests.c.repository_key == repository_key
        )

    if state:
        conditions.append(
            pull_requests.c.state == state
        )

    total = await q.count(
        pg,
        pull_requests,
        *conditions,
    )

    documents = await q.find(
        pg,
        pull_requests,
        *conditions,
        order_by=pull_requests.c.created_at.desc(),
        limit=1000,
    )

    return (
        [
            serialize(document) or {}
            for document in documents
        ],
        total,
    )


async def get_pull_request(
    identifier: str,
):
    document = await q.get(
        await current_pg(),
        pull_requests,
        identifier_filter(
            pull_requests,
            identifier,
            field="number",
        ),
    )

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Pull request not found",
        )

    return serialize(
        document
    ) or {}


async def update_pull_request(
    identifier: str,
    payload: PullRequestUpdate,
    *,
    actor_id: str,
):
    existing = await get_pull_request(
        identifier,
    )

    updates = payload.model_dump(
        exclude_unset=True
    )

    now = datetime.now(
        UTC
    )

    if updates.get(
        "state"
    ) == "merged":
        updates[
            "merged_by_user_id"
        ] = actor_id
        updates[
            "merged_at"
        ] = now

    updates[
        "updated_at"
    ] = now

    document = await q.update_one(
        await current_pg(),
        pull_requests,
        identifier_filter(
            pull_requests,
            identifier,
            field="number",
        ),
        set_=updates,
    )

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Pull request not found",
        )

    pr = serialize(
        document
    ) or {}

    await emit(
        event_type=
            f"pull_request.{pr['state']}",
        entity_type=
            "pull_request",
        entity_id=
            pr["number"],
        actor_id=
            actor_id,
        payload={
            "repository_key":
                pr["repository_key"],
            "delivery_keys":
                pr.get(
                    "delivery_keys",
                    [],
                ),
        },
    )

    return pr


async def add_review(
    *,
    pull_request_number: str,
    payload: ReviewCreate,
    actor_id: str,
):
    await get_pull_request(
        pull_request_number,
    )

    document = {
        "pull_request_number":
            pull_request_number,
        "reviewer_user_id":
            actor_id,
        "decision":
            payload.decision,
        "body":
            payload.body,
        "created_at":
            datetime.now(UTC),
    }

    created = await q.insert(
        await current_pg(),
        pull_request_reviews,
        document,
    )

    await emit(
        event_type=
            "pull_request.reviewed",
        entity_type=
            "pull_request",
        entity_id=
            pull_request_number,
        actor_id=
            actor_id,
        payload={
            "decision":
                payload.decision,
        },
    )

    return serialize(
        created
    ) or {}


async def list_reviews(
    *,
    pull_request_number: str,
):
    pg = await current_pg()

    condition = (
        pull_request_reviews.c.pull_request_number
        ==
        pull_request_number
    )

    total = await q.count(
        pg,
        pull_request_reviews,
        condition,
    )

    documents = await q.find(
        pg,
        pull_request_reviews,
        condition,
        order_by=pull_request_reviews.c.created_at.asc(),
        limit=1000,
    )

    return (
        [
            serialize(document) or {}
            for document in documents
        ],
        total,
    )
