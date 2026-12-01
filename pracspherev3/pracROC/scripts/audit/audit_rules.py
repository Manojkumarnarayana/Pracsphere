"""Source-accurate rules shared by the PR-052 to PR-057 audit runners.

The runners used to decide tenant isolation, loop queries and migration safety
from plain text markers. Those markers cannot tell a login route from a tenant
data route, a loop body from the next function in the file, or an upgrade from
its downgrade. The rules here read the syntax tree instead, so a finding means
the code really has the defect.
"""

from __future__ import annotations

import ast


ROUTE_METHODS = {"get", "post", "put", "patch", "delete"}

# API modules that legitimately resolve no X-Tenant-ID context.
#
# An exemption is not a skip: each one names the control that replaces tenant
# context, and tenant_context_violations() verifies that control route by route.
# A route added to one of these modules without the control is reported HIGH.
TENANT_CONTEXT_EXEMPTIONS = {
    "health.py": {
        "control": "NO_TENANT_DATA",
        "reason": (
            "Unauthenticated health probes. They return a static payload or a "
            "database connectivity check and read no models or tenant data."
        ),
    },
    "auth.py": {
        "control": "USER_SCOPED",
        "reason": (
            "Identity endpoints run before a tenant is selected. Login, refresh, "
            "logout, the sign-in mode (auth config), the PracAuth MFA ticket exchange, password reset and invitation lookup/acceptance are public "
            "by design (an invitation acts only on the tenant named by its "
            "hashed one-time token); every other route must authenticate the "
            "caller and act only on that caller."
        ),
        "public_routes": {
            "login",
            "refresh",
            "logout",
            "mfa_exchange",
            "auth_config",
            "password_reset_request",
            "password_reset_confirm",
            "lookup_invitation",
            "accept_invitation",
        },
    },
    "tenants.py": {
        "control": "USER_SCOPED",
        "reason": (
            "Tenant directory used to choose a tenant before an X-Tenant-ID "
            "exists. Every route authenticates the caller, and a route that "
            "addresses a tenant by path verifies the caller's active membership."
        ),
        "public_routes": set(),
        "membership_path_param": "tenant_id",
    },
    "integration_api.py": {
        "control": "SERVICE_SCOPED",
        "reason": (
            "Machine API for other PracSphere products (PR-065). Callers are "
            "OAuth2 client-credentials service clients, not users, so there is "
            "no X-Tenant-ID membership to resolve. The token endpoint is public "
            "by design; every other route resolves get_service_context, which "
            "accepts only type=service tokens of an active client and takes the "
            "tenant from the token, checks its scope with require_scope, and "
            "never takes a tenant from the request."
        ),
        "public_routes": {"token"},
        "context_dependency": "get_service_context",
        "scope_helper": "require_scope",
    },
}

# Self-service API modules: every route acts only on the caller's own rows.
#
# They need no admin or permission guard because there is nothing to authorise
# beyond "is this you": the owner (tenant and user) comes from the authenticated
# request context, never from the request. owner_scope_violations() verifies,
# route by route, that the module resolves get_tenant_context, reaches its
# scope helper, that the helper filters on every owner field, and that no
# route takes an owner id from the request. A route added without that shape
# is reported HIGH.
OWNER_SCOPED_MODULES = {
    "notifications.py": {
        "control": "OWNER_SCOPED",
        "reason": (
            "The caller's own notification inbox. Reads, read/unread marks and "
            "read-all are limited to rows of the caller's user in the current tenant."
        ),
        "scope_helper": "own_notifications",
        "owner_fields": ("tenant_id", "user_id"),
    },
    "preferences.py": {
        "control": "OWNER_SCOPED",
        "reason": (
            "The caller's own saved screen preferences. Every route reads or writes "
            "only the caller's rows in the current tenant."
        ),
        "scope_helper": "own_preferences",
        "owner_fields": ("tenant_id", "user_id"),
    },
}

# Request parameters an OWNER_SCOPED route must not accept.
OWNER_PARAMETER_NAMES = {"user_id", "owner_id", "recipient_id", "tenant_id", "x_tenant_id"}

# Request parameters a SERVICE_SCOPED route must not accept: the tenant comes
# only from the verified service token.
SERVICE_FORBIDDEN_PARAMETERS = {"tenant_id", "x_tenant_id"}

# A probe may open a session for a connectivity check, but it must not be able
# to reach tenant data: no models, repositories or services, and no ORM queries.
TENANT_DATA_IMPORT_PREFIXES = ("app.models", "app.repositories", "app.services")
ORM_QUERY_MARKERS = ("select(", ".query(", ".scalars(")

DB_SESSION_NAMES = {"db", "session"}
DB_QUERY_METHODS = {"execute", "get", "scalar", "scalars", "query"}


def route_functions(tree):
    """Yield (function node, http method) for each route on any router in the module."""
    for node in tree.body:
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue

        for decorator in node.decorator_list:
            if not isinstance(decorator, ast.Call):
                continue

            func = decorator.func

            if (
                isinstance(func, ast.Attribute)
                and isinstance(func.value, ast.Name)
                and (
                    func.value.id == "router"
                    or func.value.id.endswith("_router")
                )
                and func.attr.lower() in ROUTE_METHODS
            ):
                yield node, func.attr.lower()


def _imported_modules(tree):
    modules = []

    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            modules.append(node.module)
        elif isinstance(node, ast.Import):
            modules.extend(alias.name for alias in node.names)

    return modules


def _dependency_names(function):
    """Names passed to Depends(...) in a route function's parameter defaults."""
    names = set()

    defaults = list(function.args.defaults) + [
        default
        for default in function.args.kw_defaults
        if default is not None
    ]

    for default in defaults:
        if not isinstance(default, ast.Call):
            continue

        if not (
            isinstance(default.func, ast.Name)
            and default.func.id == "Depends"
        ):
            continue

        for arg in default.args:
            if isinstance(arg, ast.Name):
                names.add(arg.id)

    return names


def _parameter_names(function):
    args = function.args
    return {
        arg.arg
        for arg in args.posonlyargs + args.args + args.kwonlyargs
    }


def _calls(function, name):
    for node in ast.walk(function):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == name
        ):
            return True

    return False


def tenant_context_exemption(module_name):
    return TENANT_CONTEXT_EXEMPTIONS.get(module_name)


def owner_scope_exemption(module_name):
    return OWNER_SCOPED_MODULES.get(module_name)


def _module_functions(tree):
    return {
        node.name: node
        for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }


def _called_names(function):
    return {
        node.func.id
        for node in ast.walk(function)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    }


def _reaches(function, target, functions, seen=None):
    """True when function calls target directly or through module-level functions."""
    seen = set() if seen is None else seen
    called = _called_names(function)

    if target in called:
        return True

    for name in called - seen:
        seen.add(name)
        callee = functions.get(name)
        if callee is not None and _reaches(callee, target, functions, seen):
            return True

    return False


def owner_scope_violations(module_name, text):
    """Return why an owner-scoped module fails its replacement control.

    An empty list means the control holds. Modules without the exemption return
    an empty list too; callers check owner_scope_exemption() first.
    """
    exemption = owner_scope_exemption(module_name)

    if exemption is None:
        return []

    tree = ast.parse(text)
    functions = _module_functions(tree)
    helper_name = exemption["scope_helper"]
    helper = functions.get(helper_name)
    violations = []

    if helper is None:
        return [f"Scope helper {helper_name} is not defined in the module"]

    helper_source = ast.unparse(helper)
    for field in exemption["owner_fields"]:
        if field not in helper_source:
            violations.append(f"Scope helper {helper_name} does not filter on {field}")

    routes = list(route_functions(tree))
    if not routes:
        violations.append("Module declares no routes")

    for function, _method in routes:
        if "get_tenant_context" not in _dependency_names(function):
            violations.append(
                f"Route {function.name} does not resolve get_tenant_context"
            )

        if not _reaches(function, helper_name, functions):
            violations.append(
                f"Route {function.name} does not scope its query through {helper_name}"
            )

        owner_params = _parameter_names(function) & OWNER_PARAMETER_NAMES
        if owner_params:
            violations.append(
                f"Route {function.name} takes {', '.join(sorted(owner_params))} "
                "from the request"
            )

    return violations


def tenant_context_violations(module_name, text):
    """Return why an exempt module fails its replacement control.

    An empty list means the exemption holds. Modules without an exemption
    return an empty list too; callers check tenant_context_exemption() first.
    """
    exemption = tenant_context_exemption(module_name)

    if exemption is None:
        return []

    violations = []

    tree = ast.parse(text)

    if exemption["control"] == "NO_TENANT_DATA":
        for module in _imported_modules(tree):
            if module.startswith(TENANT_DATA_IMPORT_PREFIXES):
                violations.append(
                    f"Module is exempt as NO_TENANT_DATA but imports {module}"
                )

        for marker in ORM_QUERY_MARKERS:
            if marker in text:
                violations.append(
                    f"Module is exempt as NO_TENANT_DATA but references {marker}"
                )

        return violations

    public_routes = exemption.get("public_routes", set())

    if exemption["control"] == "SERVICE_SCOPED":
        return _service_scope_violations(tree, exemption, public_routes)

    membership_param = exemption.get("membership_path_param")

    for function, _method in route_functions(tree):
        authenticated = "get_current_user" in _dependency_names(function)

        if function.name in public_routes:
            continue

        if not authenticated:
            violations.append(
                f"Route {function.name} is neither a declared public route "
                "nor authenticated with get_current_user"
            )

        if (
            membership_param
            and membership_param in _parameter_names(function)
            and not _calls(function, "get_membership")
        ):
            violations.append(
                f"Route {function.name} takes {membership_param} but does not "
                "verify the caller's membership with get_membership"
            )

    return violations


def _service_scope_violations(tree, exemption, public_routes):
    """SERVICE_SCOPED: every non-public route authenticates a service client and checks scope."""
    dependency = exemption["context_dependency"]
    scope_helper = exemption["scope_helper"]
    violations = []
    routes = list(route_functions(tree))

    if not routes:
        violations.append("Module declares no routes")

    for function, _method in routes:
        dependencies = _dependency_names(function)

        if "get_current_user" in dependencies:
            violations.append(
                f"Route {function.name} authenticates a user; SERVICE_SCOPED "
                "routes accept only service tokens"
            )

        forbidden = _parameter_names(function) & SERVICE_FORBIDDEN_PARAMETERS
        if forbidden:
            violations.append(
                f"Route {function.name} takes {', '.join(sorted(forbidden))} "
                "from the request"
            )

        if function.name in public_routes:
            continue

        if dependency not in dependencies:
            violations.append(
                f"Route {function.name} is neither a declared public route "
                f"nor authenticated with {dependency}"
            )

        if not _calls(function, scope_helper):
            violations.append(
                f"Route {function.name} does not check its scope with {scope_helper}"
            )

    return violations


def _is_db_query(node):
    return (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id in DB_SESSION_NAMES
        and node.func.attr in DB_QUERY_METHODS
    )


def _repeated_nodes(node):
    """Sub-nodes that run once per iteration of a loop or comprehension.

    The iterable of a for loop, and of a comprehension's first generator, is
    evaluated once and is therefore excluded.
    """
    if isinstance(node, (ast.For, ast.AsyncFor)):
        return list(node.body)

    if isinstance(node, ast.While):
        return [node.test] + list(node.body)

    if isinstance(
        node,
        (ast.ListComp, ast.SetComp, ast.GeneratorExp, ast.DictComp),
    ):
        repeated = []

        if isinstance(node, ast.DictComp):
            repeated.extend([node.key, node.value])
        else:
            repeated.append(node.elt)

        for index, generator in enumerate(node.generators):
            repeated.extend(generator.ifs)

            if index > 0:
                repeated.append(generator.iter)

        return repeated

    return []


def loop_queries(text):
    """Return (line, call) for each database query issued once per loop iteration."""
    tree = ast.parse(text)
    hits = set()

    for node in ast.walk(tree):
        for repeated in _repeated_nodes(node):
            for child in ast.walk(repeated):
                if _is_db_query(child):
                    hits.add(
                        (
                            child.lineno,
                            f"{child.func.value.id}.{child.func.attr}(",
                        )
                    )

    return sorted(hits)


def migration_operations(text, operation, function_name):
    """Return line numbers of op.<operation>(...) calls inside one migration function."""
    tree = ast.parse(text)
    lines = []

    for node in tree.body:
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue

        if node.name != function_name:
            continue

        for child in ast.walk(node):
            if (
                isinstance(child, ast.Call)
                and isinstance(child.func, ast.Attribute)
                and isinstance(child.func.value, ast.Name)
                and child.func.value.id == "op"
                and child.func.attr == operation
            ):
                lines.append(child.lineno)

    return sorted(lines)
