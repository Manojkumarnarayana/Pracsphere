from fastapi import FastAPI

from app import crypto
from app.leads import router as leads_router


def create_app() -> FastAPI:
    # Fail closed: without a PII key the API would have to store leads in clear, so it does not start.
    if not crypto.key_configured():
        raise RuntimeError("LEADS_PII_KEYS is missing or invalid: set a Fernet key in .env.docker (see app/crypto.py)")
    app = FastAPI(
        title="pracSphere site API",
        version="0.1.0",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(leads_router)
    app.include_router(__import__("app.governance", fromlist=["router"]).router)  # contract 13 (gap1 P1-09)
    return app


app = create_app()
