from __future__ import annotations

import json
import logging
import threading
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .auth import AppAccessDenied
from .config import get_settings
from .routers import meta, platform, portal, tds, tds_more, work

log = logging.getLogger("prac")
access_log = logging.getLogger("prac.access")


class JsonFormatter(logging.Formatter):
    """Structured JSON lines; never PAN or token values (only ids are logged)."""

    def format(self, record: logging.LogRecord) -> str:
        d = {"ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S"), "level": record.levelname, "logger": record.name, "msg": record.getMessage()}
        for k in ("request_id", "user_id", "tenant_id", "method", "path", "status", "ms"):
            if hasattr(record, k):
                d[k] = getattr(record, k)
        return json.dumps(d)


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
    app = FastAPI(title=s.app_name, version=s.app_version, docs_url="/api/docs", openapi_url="/api/openapi.json", redoc_url=None,
                  lifespan=lifespan)
    if s.cors_origins:
        app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in s.cors_origins.split(",") if o.strip()],
                           allow_methods=["*"], allow_headers=["*"])

    @app.middleware("http")
    async def request_log(request: Request, call_next):  # noqa: ANN001, ANN202
        rid = request.headers.get("x-request-id") or uuid.uuid4().hex[:16]
        t0 = time.perf_counter()
        response = await call_next(request)
        user = getattr(request.state, "user", None)
        access_log.info("request", extra={"request_id": rid, "user_id": getattr(user, "pracauth_user_id", None),
                                          "tenant_id": getattr(user, "tenant_id", None), "method": request.method,
                                          "path": request.url.path, "status": response.status_code,
                                          "ms": round((time.perf_counter() - t0) * 1000, 1)})
        response.headers["X-Request-ID"] = rid
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        return response

    @app.exception_handler(AppAccessDenied)
    def _denied(_: Request, __: AppAccessDenied):
        return JSONResponse({"error": "app_access_denied",
                             "detail": f"You do not have access to {s.app_name}. Ask your administrator."}, status_code=403)

    @app.exception_handler(RequestValidationError)
    def _invalid(_: Request, exc: RequestValidationError):
        return JSONResponse({"detail": {"code": "invalid_input", "message": "Invalid input",
                                        "errors": jsonable_errors(exc)}}, status_code=422)

    app.include_router(platform.router, prefix="/api")
    register_app_routers(app)
    return app


def jsonable_errors(exc: RequestValidationError) -> list[dict]:
    out = []
    for e in exc.errors():
        out.append({"loc": [str(x) for x in e.get("loc", ())], "msg": str(e.get("msg", "")), "type": e.get("type", "")})
    return out


def register_app_routers(app: FastAPI) -> None:
    from .services import hooks  # noqa: F401  (registers checklist hooks)

    from .routers import books  # contract 24: payments from PracBills

    from .routers import client_sync  # contract 25: client sync with PracHub

    for r in (meta, work, tds_more, books, client_sync, tds, portal, portal.share):  # tds_more first: /tds/challans/matching before /tds/challans/{cid}
        app.include_router(r.router, prefix="/api")
    from .routers import mcp_tools

    app.include_router(mcp_tools.router, prefix="/api")  # MCP tools for PracMCP (contract 9)
    app.include_router(__import__("app.routers.governance", fromlist=["router"]).router, prefix="/api")  # contract 13 (gap1 P1-09)


def setup_logging() -> None:
    root = logging.getLogger("prac")
    if not root.handlers:
        h = logging.StreamHandler()
        h.setFormatter(JsonFormatter())
        root.addHandler(h)
        root.setLevel(logging.INFO)
        root.propagate = False


setup_logging()
app = create_app()
