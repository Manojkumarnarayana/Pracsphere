from pydantic import BaseModel, ConfigDict, Field


class ProvenanceBuildRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    attribution_id: str = Field(min_length=1, max_length=160)


class ProvenanceEdgeCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    attribution_id: str = Field(min_length=1, max_length=160)
    source_node_key: str = Field(min_length=1, max_length=300)
    target_node_key: str = Field(min_length=1, max_length=300)
    relationship: str = Field(min_length=2, max_length=120)
    confidence_percent: float = Field(default=50, ge=0, le=100)
