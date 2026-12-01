from pydantic import BaseModel,ConfigDict,Field

class SwarmPlaybookVersionCreate(BaseModel):
    model_config=ConfigDict(str_strip_whitespace=True,extra="forbid")
    playbook_key:str=Field(min_length=2,max_length=120)
    version_label:str=Field(min_length=1,max_length=80)
    notes:str|None=Field(default=None,max_length=5000)

class SwarmOutcomeBenchmarkRequest(BaseModel):
    model_config=ConfigDict(str_strip_whitespace=True,extra="forbid")
    playbook_key:str=Field(min_length=2,max_length=120)
