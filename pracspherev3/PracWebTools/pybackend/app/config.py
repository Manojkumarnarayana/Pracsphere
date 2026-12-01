from __future__ import annotations

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


def sqlite_url_for_path(db_path: Path) -> str:
    """Build a SQLAlchemy-compatible SQLite URL for Windows and POSIX paths."""
    resolved = db_path.resolve()
    # SQLAlchemy expects forward slashes; three slashes + drive path on Windows.
    return f"sqlite:///{resolved.as_posix()}"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "pybackend"
    app_env: str = "development"
    app_port: int = 8100
    app_version: str = "0.1.0"
    allowed_origins: str = "http://localhost:5921,http://127.0.0.1:5921"
    database_url: str = "sqlite:///./data/sbi_extractions.db"
    poppler_path: str | None = None
    tesseract_cmd: str | None = None
    tessdata_prefix: str | None = None
    ai_cleanup_api_key: str | None = None
    ai_cleanup_base_url: str = "https://api.openai.com/v1"
    ai_cleanup_model: str = "gpt-4o-mini"
    ai_cleanup_timeout_seconds: int = 60
    debug_ocr_tables: bool = False

    # PracSphere platform contract 3 (PLATFORM-CONTRACTS.md): app manifest. Only read by GET /api/manifest.
    app_key: str = "pracwebtools"
    web_url: str = "https://tools.db2.in"
    api_url: str = ""  # blank -> same as web_url (nginx proxies /api/manifest and /api/health to the backend)

    # PracAuth sign-in (PLATFORM-CONTRACTS.md "Authentication and access"; gap1 P0-01). There is no local login and no
    # open mode: when PracAuth cannot be reached every protected route answers 503. Desktop mode (below) is the only
    # exception and is authenticated by its per-run token instead.
    pracauth_url: str = "http://127.0.0.1:8001"
    pracauth_issuer: str = "https://auth.db2.in"
    pracauth_tenant: str = "pracsphere"
    pracauth_tenant_id: str = ""  # when set, tokens from any other tenant are refused (and legacy rows belong to it)
    pracauth_strict: bool = False  # also introspect every token (live session check; needs pracauth_admin_key)
    pracauth_admin_key: str = ""
    sign_in_origin: str = "https://auth.db2.in"

    # Stored SBI extractions: retention (gap1 P0-01, ai-context/04 D4/D5). 0 disables the purge.
    sbi_retention_days: int = 30
    sbi_purge_interval_minutes: int = 60
    sbi_purge_legacy: bool = False  # also purge rows stored before sign-in existed (no owner); Sai decides

    # Saved working data of the web UI (app_state, ai-context/04 D9): largest JSON value accepted per key.
    state_max_value_bytes: int = 5 * 1024 * 1024
    # One-time copy into a new Postgres database (D11): the old SQLite file to read SBI history from. Blank = none.
    # Copied only when the target holds no SBI extractions yet; the source file is only read, never changed.
    legacy_sqlite_url: str = ""

    @property
    def public_web_url(self) -> str:
        return self.web_url.strip().rstrip("/")

    @property
    def public_api_url(self) -> str:
        return (self.api_url.strip() or self.public_web_url).rstrip("/")

    desktop_mode: bool = Field(default=False, validation_alias="PRACSPHERE_DESKTOP_MODE")
    desktop_token: str | None = Field(default=None, validation_alias="PRACSPHERE_DESKTOP_TOKEN")
    data_dir: str | None = Field(default=None, validation_alias="PRACSPHERE_DATA_DIR")
    upload_dir: str | None = Field(default=None, validation_alias="PRACSPHERE_UPLOAD_DIR")
    output_dir: str | None = Field(default=None, validation_alias="PRACSPHERE_OUTPUT_DIR")
    temp_dir: str | None = Field(default=None, validation_alias="PRACSPHERE_TEMP_DIR")
    log_dir: str | None = Field(default=None, validation_alias="PRACSPHERE_LOG_DIR")

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.allowed_origins.split(",") if origin.strip()]

    def resolve_data_paths(self) -> dict[str, Path]:
        """Return writable application directories (desktop or development defaults)."""
        if self.data_dir:
            root = Path(self.data_dir)
            data = root if root.name.lower() == "data" else root / "data"
            base = data.parent
        else:
            base = Path(".")
            data = Path("./data")

        uploads = Path(self.upload_dir) if self.upload_dir else base / "uploads"
        outputs = Path(self.output_dir) if self.output_dir else base / "outputs"
        temp = Path(self.temp_dir) if self.temp_dir else base / "temp"
        logs = Path(self.log_dir) if self.log_dir else base / "logs"
        cache = base / "cache"

        return {
            "base": base,
            "data": data,
            "uploads": uploads,
            "outputs": outputs,
            "temp": temp,
            "logs": logs,
            "cache": cache,
        }


def load_settings() -> Settings:
    return Settings()


settings = load_settings()


def reload_settings() -> Settings:
    """Reload settings from the current environment (used by desktop entry / tests)."""
    global settings
    settings = load_settings()
    return settings
