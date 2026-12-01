"""Settings, read from the environment (and backend/.env when present).

Every PracSphere v3 app shares these names; app-specific settings are added below the marked line.
"""
from __future__ import annotations

from functools import lru_cache

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env.example", ".env"), env_file_encoding="utf-8", extra="ignore")

    # ---- identity of this app (also used in the manifest and in activity events) ----
    app_key: str = "pracoffice"
    app_name: str = "PracOffice"
    app_version: str = "0.1.0"
    web_url: str = "http://127.0.0.1:5991"  # public URL of the web app (manifest)
    api_url: str = "http://127.0.0.1:8990"  # public URL of the API (manifest)

    # ---- database ----
    database_url: str = "sqlite:///./data/pracoffice.db"

    # ---- PracAuth (the only sign-in; there is no local login) ----
    pracauth_url: str = "http://127.0.0.1:8001"
    pracauth_issuer: str = "https://auth.db2.in"
    pracauth_tenant: str = "pracsphere"
    app_env: str = "production"  # local | test | production; only local and test may run without PRACAUTH_TENANT_ID (prod1 PR-01)
    pracauth_tenant_id: str = ""  # required outside APP_ENV=local|test; tokens from any other tenant are refused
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
    storage_dir: str = "./data/files"  # file bodies (versions, renditions); keys look like ab/<32 hex>
    max_upload_mb: int = 100
    # LibreOffice for previews and conversions of legacy / ODF / RTF / WPS files. Empty or missing = those answer 501.
    soffice_path: str = "soffice"
    convert_timeout_s: int = 90
    convert_max_parallel: int = 2
    # Optional virus scan through clamd (INSTREAM). Empty host = files are marked "not scanned", never "clean".
    clamd_host: str = ""
    clamd_port: int = 3310
    archive_max_entries: int = 5000
    archive_max_extract_mb: int = 200

    @model_validator(mode="after")
    def _require_tenant_pin(self) -> "Settings":
        """prod1 PR-01 (E2E audit 1, D-J10-01): with PRACAUTH_TENANT_ID empty the tenant check is skipped and a grant held
        in ANY PracAuth tenant is accepted, so outside APP_ENV=local|test the app refuses to start."""
        if self.app_env.strip().lower() not in ("local", "test") and not self.pracauth_tenant_id.strip():
            raise ValueError("PRACAUTH_TENANT_ID must be set outside APP_ENV=local|test "
                             "(otherwise tokens of every PracAuth tenant are accepted)")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
