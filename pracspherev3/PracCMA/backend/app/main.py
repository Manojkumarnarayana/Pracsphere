from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .auth import AppAccessDenied
from .config import get_settings
from .routers import platform, launcher

log = logging.getLogger("prac")


def create_app() -> FastAPI:
    s = get_settings()
    app = FastAPI(title=s.app_name, version=s.app_version, docs_url="/api/docs", openapi_url="/api/openapi.json",
                  redoc_url=None)
    if s.cors_origins:
        app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in s.cors_origins.split(",") if o.strip()],
                           allow_methods=["*"], allow_headers=["*"])

    @app.exception_handler(AppAccessDenied)
    def _denied(_: Request, __: AppAccessDenied):
        return JSONResponse({"error": "app_access_denied",
                             "detail": f"You do not have access to {s.app_name}. Ask your administrator."}, status_code=403)

    @app.exception_handler(RequestValidationError)
    def _invalid(_: Request, exc: RequestValidationError):
        return JSONResponse({"detail": {"code": "invalid_input", "message": "Invalid input",
                                        "errors": jsonable_errors(exc)}}, status_code=422)

    app.include_router(platform.router, prefix="/api")
    app.include_router(launcher.router, prefix="/api", tags=["launcher"])
    register_app_routers(app)
    return app


def jsonable_errors(exc: RequestValidationError) -> list[dict]:
    out = []
    for e in exc.errors():
        out.append({"loc": [str(x) for x in e.get("loc", ())], "msg": str(e.get("msg", "")), "type": e.get("type", "")})
    return out


def register_app_routers(app: FastAPI) -> None:
    """App-specific routers are added here."""
    from .routers import cma, integrations, mcp_tools, project
    app.include_router(cma.router, prefix="/api")
    app.include_router(integrations.router, prefix="/api")  # PracFinancials statements, pracROC company master (contract 28)
    app.include_router(project.router, prefix="/api")  # project report (business plan) on a CMA report
    app.include_router(mcp_tools.router, prefix="/api")  # MCP tools for pracMCP (contract 9)


app = create_app()
