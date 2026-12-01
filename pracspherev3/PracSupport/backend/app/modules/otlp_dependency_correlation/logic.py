from __future__ import annotations


def correlate_dependencies(
    service_signals: list[dict],
) -> dict:
    unhealthy = {
        str(
            row.get(
                "service_key"
            )
        )
        for row in service_signals
        if row.get(
            "anomaly"
        ) is True
    }

    edges = []

    for row in service_signals:
        service = str(
            row.get(
                "service_key"
            )
        )

        for dependency in row.get(
            "dependencies",
            [],
        ):
            dependency_key = str(
                dependency
            )

            if (
                service in unhealthy
                and dependency_key in unhealthy
            ):
                edges.append(
                    {
                        "service_key": service,
                        "dependency_key": dependency_key,
                        "correlated": True,
                    }
                )

    return {
        "unhealthy_services": sorted(
            unhealthy
        ),
        "correlated_edges": edges,
        "automatic_root_cause_assignment": False,
    }
