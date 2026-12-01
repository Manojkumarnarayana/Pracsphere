"""gap1 P1-05 Pass A only: a stand-in for PracFinance POST /api/int/billing-requests on 127.0.0.1:49040.

Answers like PracFinance (P1-02): one draft invoice per Idempotency-Key, status invoice_drafted. The real PracFinance
side (draft invoice from the engagement fee, maker-checker approval) was proven in the P1-02 UAT; this batch changes
only who raises the request (pracROC staff, any time). Never expose this port.
"""
from __future__ import annotations

import os

import uvicorn
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

SEEN: dict[str, dict] = {}


async def billing(request: Request) -> JSONResponse:
    if not request.headers.get("x-prac-service-key"):
        return JSONResponse({"code": "invalid_service_key"}, status_code=401)
    key = request.headers.get("idempotency-key", "")
    body = await request.json()
    if key not in SEEN:
        SEEN[key] = {"request_id": f"req-{len(SEEN) + 1}", "status": "invoice_drafted", "message": "Draft invoice created",
                     "invoice_id": f"inv-{len(SEEN) + 1}", "invoice_number": f"UAT-DRAFT-{len(SEEN) + 1:04d}", "created": True,
                     "source": body.get("source_app")}
        return JSONResponse(SEEN[key], status_code=202)
    return JSONResponse({**SEEN[key], "created": False}, status_code=200)


async def listing(request: Request) -> JSONResponse:
    return JSONResponse({"items": list(SEEN.values())})


app = Starlette(routes=[Route("/api/int/billing-requests", billing, methods=["POST"]),
                        Route("/api/int/billing-requests", listing, methods=["GET"])])

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=int(os.environ.get("UAT_FIN_PORT", "49040")))
