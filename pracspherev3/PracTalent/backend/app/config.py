"""Settings, read from the environment (and backend/.env when present).

Every PracSphere v3 app shares these names; app-specific settings are added below the marked line.
"""
from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env.example", ".env"), env_file_encoding="utf-8", extra="ignore")

    # ---- identity of this app (also used in the manifest and in activity events) ----
    app_key: str = "practalent"
    app_name: str = "PracTalent"
    app_version: str = "0.1.0"
    web_url: str = "http://127.0.0.1:5561"  # public URL of the web app (manifest)
    api_url: str = "http://127.0.0.1:8560"  # public URL of the API (manifest)

    # ---- database ----
    database_url: str = "sqlite:///./data/practalent.db"

    # ---- PracAuth (the only sign-in; there is no local login) ----
    pracauth_url: str = "http://127.0.0.1:8001"
    pracauth_issuer: str = "https://auth.db2.in"
    pracauth_tenant: str = "pracsphere"
    pracauth_tenant_id: str = ""  # when set, tokens from any other tenant are refused
    pracauth_admin_key: str = ""  # only needed for introspection / user admin
    pracauth_strict: bool = False  # also introspect every token (live session check)
    sign_in_origin: str = "https://auth.db2.in"

    # ---- PracHub (party master + activity feed) ----
    hub_url: str = "http://127.0.0.1:8930"
    hub_web_url: str = ""  # PracHub's web address, for the "Open PracHub" link in the app grid; empty = no link
    hub_service_key: str = ""  # sent as X-Prac-Service-Key on calls to PracHub; empty = do not send events

    # ---- incoming service-to-service keys (interim until PracAuth issues service tokens) ----
    # Format: "<caller>:<sha256 hex of key>:<scope>|<scope>;<caller2>:..."
    service_keys: str = ""

    cors_origins: str = ""  # comma separated; empty = same-origin only (Vite proxy / nginx)

    # ---- app-specific settings below this line ----
    max_resume_mb: int = 10  # largest resume or certificate file (PDF, Word, image)


@lru_cache
def get_settings() -> Settings:
    return Settings()
