from pydantic import BaseModel, ConfigDict, Field


class GovernedCaseAiProfileUpsert(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    key: str = Field(min_length=2, max_length=120)
    model: str = Field(min_length=1, max_length=300)
    endpoint: str | None = Field(default=None, max_length=2000)
    batch20_21_policy_key: str = Field(min_length=2, max_length=160)
    prompt_version: str = Field(default="v1", max_length=80)
    active: bool = False


class GovernedCaseAiRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    case_id: str = Field(min_length=1, max_length=160)
    profile_key: str = Field(default="LOCAL-CASE-AI", max_length=120)
    title: str = Field(min_length=2, max_length=1000)
    description: str = Field(min_length=2, max_length=50000)
    requested_outputs: list[str] = Field(
        default_factory=lambda: [
            "summary",
            "classification",
            "recommended_next_steps",
            "knowledge_draft",
        ],
        max_length=20,
    )
