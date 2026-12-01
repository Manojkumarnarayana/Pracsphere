from pydantic import BaseModel,ConfigDict,Field

class KnowledgeGapDraftCreate(BaseModel):
    model_config=ConfigDict(str_strip_whitespace=True,extra="forbid")
    backlog_item_id:str=Field(min_length=1,max_length=160)
    title:str=Field(min_length=2,max_length=500)
    body:str=Field(min_length=2,max_length=50000)

class KnowledgeGapDraftDecision(BaseModel):
    model_config=ConfigDict(str_strip_whitespace=True,extra="forbid")
    draft_id:str=Field(min_length=1,max_length=160)
    decision:str=Field(pattern="^(submit_review|request_changes|discard)$")
    notes:str|None=Field(default=None,max_length=5000)
