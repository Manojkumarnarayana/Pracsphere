from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class IdentityProviderCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    key: str = Field(
        min_length=2,
        max_length=120,
        pattern=r"^[A-Z][A-Z0-9_.-]+$",
    )
    name: str = Field(min_length=2, max_length=300)
    protocol: Literal["oidc", "saml"] = "oidc"

    domains: list[str] = Field(default_factory=list)

    issuer: str | None = Field(default=None, max_length=2000)
    metadata_url: str | None = Field(default=None, max_length=2000)

    authorization_endpoint: str | None = Field(default=None, max_length=2000)
    token_endpoint: str | None = Field(default=None, max_length=2000)
    userinfo_endpoint: str | None = Field(default=None, max_length=2000)

    client_id: str | None = Field(default=None, max_length=1000)
    client_secret_vault_key: str | None = Field(default=None, max_length=160)

    saml_entity_id: str | None = Field(default=None, max_length=2000)
    saml_sso_url: str | None = Field(default=None, max_length=2000)
    saml_certificate: str | None = Field(default=None, max_length=50000)

    jit_enabled: bool = True
    default_role_keys: list[str] = Field(default_factory=list)
    claim_mappings: dict = Field(default_factory=dict)
    active: bool = True


class DomainDiscoveryRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    email: str = Field(min_length=3, max_length=500)


class JitPreviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider_key: str = Field(min_length=2, max_length=120)
    claims: dict = Field(default_factory=dict)


class ScimTokenCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    name: str = Field(min_length=2, max_length=300)
    expires_in_days: int | None = Field(default=365, ge=1, le=3650)


class ScimUserCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="allow")

    userName: str = Field(min_length=3, max_length=500)
    active: bool = True
    displayName: str | None = Field(default=None, max_length=500)
    name: dict = Field(default_factory=dict)
    emails: list[dict] = Field(default_factory=list)


class ScimGroupCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="allow")

    displayName: str = Field(min_length=1, max_length=500)
    members: list[dict] = Field(default_factory=list)