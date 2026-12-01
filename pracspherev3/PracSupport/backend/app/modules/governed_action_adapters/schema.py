from pydantic import BaseModel,ConfigDict,Field

class ActionAdapterProfileUpsert(BaseModel):
    model_config=ConfigDict(str_strip_whitespace=True,extra="forbid")
    key:str=Field(min_length=2,max_length=120)
    name:str=Field(min_length=2,max_length=300)
    adapter_type:str=Field(pattern="^(webhook|internal_queue)$")
    endpoint:str|None=Field(default=None,max_length=2000)
    allowed_action_types:list[str]=Field(default_factory=list,max_length=100)
    active:bool=False

class ActionExecutionRequestCreate(BaseModel):
    model_config=ConfigDict(str_strip_whitespace=True,extra="forbid")
    plan_id:str=Field(min_length=1,max_length=160)
    step_id:str=Field(min_length=1,max_length=160)
    adapter_key:str=Field(min_length=2,max_length=120)
    action_payload:dict=Field(default_factory=dict)
