from __future__ import annotations

import logging
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .auth import AppAccessDenied
from .config import get_settings
from .routers import platform, launcher

log = logging.getLogger("prac")


@asynccontextmanager
async def lifespan(app: FastAPI):  # noqa: ANN201
    stop = threading.Event()
    if get_settings().worker_in_api:
        from .worker import loop

        threading.Thread(target=loop, args=(stop,), daemon=True, name="prac-worker").start()
    yield
    stop.set()


def create_app() -> FastAPI:
    s = get_settings()
    app = FastAPI(title=s.app_name, version=s.app_version, docs_url="/api/docs", openapi_url="/api/openapi.json",
                  redoc_url=None, lifespan=lifespan)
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
    from .routers import engagements, governance, mcp_tools, meetings, meta, registers, search, work

    for r in (meta, work, engagements, meetings, registers, search, mcp_tools):
        app.include_router(r.router, prefix="/api")
    app.include_router(governance.router, prefix="/api")  # retention and purge (contract 13)


app = create_app()
