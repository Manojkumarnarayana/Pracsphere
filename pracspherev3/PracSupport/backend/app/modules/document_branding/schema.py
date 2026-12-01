from pydantic import BaseModel, ConfigDict, Field


class DocumentBrandProfileUpsert(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    key: str = Field(min_length=2, max_length=120)
    company_name: str = Field(min_length=2, max_length=300)
    header_text: str | None = Field(default=None, max_length=1000)
    footer_text: str | None = Field(default=None, max_length=1000)
    logo_path: str | None = Field(default=None, max_length=2000)
    primary_hex: str = Field(default="#111111", max_length=20)
    secondary_hex: str = Field(default="#666666", max_length=20)
    font_name: str = Field(default="Arial", max_length=100)
    active: bool = True