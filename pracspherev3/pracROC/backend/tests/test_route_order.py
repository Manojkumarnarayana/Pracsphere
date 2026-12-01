import re

from app.api.router import api_router


def leaf_routes(router):
    """Routes in matching order: inclusion order, then order inside each router."""
    for route in router.routes:
        inner = getattr(route, "original_router", None)
        if inner is not None:
            yield from leaf_routes(inner)
        elif getattr(route, "methods", None):
            yield route.path, frozenset(route.methods)


def as_regex(path):
    return "^" + re.sub(r"\{[^}]+\}", "[^/]+", path) + "$"


def test_no_fixed_path_is_shadowed_by_an_earlier_parameterised_route():
    # e.g. GET /release-acceptance/history registered after
    # GET /release-acceptance/{acceptance_id} is never reached: "history" is
    # parsed as the id and rejected with 422.
    routes = list(leaf_routes(api_router))
    shadowed = []

    for index, (path, methods) in enumerate(routes):
        for other_path, other_methods in routes[:index]:
            if other_path == path or "{" not in other_path or not methods & other_methods:
                continue
            if re.match(as_regex(other_path), path):
                shadowed.append(f"{sorted(methods & other_methods)} {path} <- {other_path}")

    assert shadowed == []
