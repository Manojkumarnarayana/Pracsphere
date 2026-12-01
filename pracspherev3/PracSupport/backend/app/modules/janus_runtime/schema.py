from pydantic import BaseModel, ConfigDict, Field


class JanusRegistrationCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    key: str = Field(min_length=2, max_length=120)
    base_url: str = Field(min_length=3, max_length=1000)
    sip_uri: str = Field(min_length=3, max_length=500)
    registrar: str | None = Field(default=None, max_length=500)
    username: str = Field(min_length=1, max_length=300)
    secret_env_key: str = Field(min_length=2, max_length=300)
    display_name: str | None = Field(default=None, max_length=300)
    proxy: str | None = Field(default=None, max_length=500)
    active: bool = True