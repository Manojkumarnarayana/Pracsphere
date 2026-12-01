from pydantic import BaseModel, ConfigDict, Field


class KnowledgeDuplicateScanRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    draft_id: str = Field(min_length=1, max_length=160)


class KnowledgeReviewerAssignmentCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    draft_id: str = Field(min_length=1, max_length=160)
    reviewer_user_id: str = Field(min_length=1, max_length=160)
    due_at: str | None = None
