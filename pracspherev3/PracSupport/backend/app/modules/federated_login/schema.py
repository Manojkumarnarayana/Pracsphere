from pydantic import BaseModel, ConfigDict, Field


class OidcStartRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    provider_key: str = Field(min_length=2, max_length=120)
    redirect_uri: str = Field(min_length=5, max_length=2000)


class OidcCallbackRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    state: str = Field(min_length=16, max_length=1000)
    code: str = Field(min_length=1, max_length=10000)
    redirect_uri: str = Field(min_length=5, max_length=2000)


class SamlAcsRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    provider_key: str = Field(min_length=2, max_length=120)
    saml_response: str = Field(min_length=20, max_length=300000)


class MetadataRefreshRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    provider_key: str = Field(min_length=2, max_length=120)


class ScimRoleMappingCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    group_name: str = Field(min_length=1, max_length=500)
    role_keys: list[str] = Field(default_factory=list)
    workspace_role: str | None = Field(default=None, max_length=80)
    active: bool = True