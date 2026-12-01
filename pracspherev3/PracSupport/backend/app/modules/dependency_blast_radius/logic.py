from __future__ import annotations

from collections import deque


def calculate_blast_radius(
    *,
    root_service: str,
    dependency_edges: list[tuple[str, str]],
    max_depth: int = 10,
) -> dict:
    reverse_graph: dict[str, set[str]] = {}

    for caller, dependency in dependency_edges:
        reverse_graph.setdefault(
            dependency,
            set(),
        ).add(
            caller
        )

    visited = {
        root_service
    }

    queue = deque(
        [
            (
                root_service,
                0,
            )
        ]
    )

    impacted = []

    while queue:
        service, depth = queue.popleft()

        if depth >= max(
            0,
            int(
                max_depth
            ),
        ):
            continue

        for dependent in sorted(
            reverse_graph.get(
                service,
                set(),
            )
        ):
            if dependent in visited:
                continue

            visited.add(
                dependent
            )

            impacted.append(
                {
                    "service_key": dependent,
                    "depth": depth + 1,
                }
            )

            queue.append(
                (
                    dependent,
                    depth + 1,
                )
            )

    return {
        "root_service": root_service,
        "impacted_services": impacted,
        "blast_radius_count": len(
            impacted
        ),
        "simulation_only": True,
        "automatic_incident_creation": False,
    }
