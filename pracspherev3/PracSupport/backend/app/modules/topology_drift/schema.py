from pydantic import BaseModel, ConfigDict, Field


class TopologyDriftRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    previous_graph_view_id: str | None = Field(default=None, max_length=160)
    current_graph_view_id: str | None = Field(default=None, max_length=160)
    alert_threshold: int = Field(default=1, ge=1, le=10000)
