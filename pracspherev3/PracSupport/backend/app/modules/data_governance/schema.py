from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ClassificationCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    key: str = Field(
        min_length=2,
        max_length=120,
        pattern=r"^[A-Z][A-Z0-9_-]+$",
    )
    name: str = Field(min_length=2, max_length=300)
    level: Literal[
        "public",
        "internal",
        "confidential",
        "restricted",
    ] = "internal"
    description: str | None = Field(default=None, max_length=10000)
    active: bool = True


class RetentionPolicyCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    key: str = Field(
        min_length=2,
        max_length=120,
        pattern=r"^[A-Z][A-Z0-9_-]+$",
    )
    name: str = Field(min_length=2, max_length=300)
    collection_name: str = Field(min_length=2, max_length=160)
    date_field: str = Field(default="created_at", max_length=160)
    retention_days: int = Field(ge=1, le=36500)
    action: Literal[
        "report",
        "archive",
        "delete",
    ] = "report"
    dry_run: bool = True
    active: bool = True


class ResidencyPolicyCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    key: str = Field(
        min_length=2,
        max_length=120,
        pattern=r"^[A-Z][A-Z0-9_-]+$",
    )
    name: str = Field(min_length=2, max_length=300)
    allowed_regions: list[str] = Field(default_factory=list)
    restricted_regions: list[str] = Field(default_factory=list)
    data_classes: list[str] = Field(default_factory=list)
    active: bool = True


class FieldEncryptionPolicyCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    key: str = Field(
        min_length=2,
        max_length=120,
        pattern=r"^[A-Z][A-Z0-9_-]+$",
    )
    name: str = Field(min_length=2, max_length=300)
    collection_name: str = Field(min_length=2, max_length=160)
    field_paths: list[str] = Field(default_factory=list)
    classification_key: str | None = Field(default=None, max_length=120)
    key_vault_secret: str | None = Field(default=None, max_length=160)
    active: bool = True


class AuditExportCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    format: Literal["json", "csv"] = "json"
    sources: list[str] = Field(default_factory=list)
    date_from: str | None = None
    date_to: str | None = None