from pydantic import BaseModel, ConfigDict, Field


class OutcomeEvidenceCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    attribution_id: str = Field(min_length=1, max_length=160)
    evidence_type: str = Field(min_length=2, max_length=120)
    source_reference: str = Field(min_length=1, max_length=1000)
    description: str | None = Field(default=None, max_length=10000)
    confidence_percent: float = Field(default=50, ge=0, le=100)


class OutcomeEvidenceReviewCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    evidence_id: str = Field(min_length=1, max_length=160)
    decision: str = Field(pattern="^(accept|reject|needs_more_evidence)$")
    notes: str | None = Field(default=None, max_length=5000)
