from pydantic import BaseModel,ConfigDict,Field

class CanaryHealthCheckCreate(BaseModel):
    model_config=ConfigDict(str_strip_whitespace=True,extra="forbid")
    canary_run_id:str=Field(min_length=1,max_length=160)
    healthy:bool
    error_rate_percent:float=Field(default=0,ge=0,le=100)
    latency_ms:float|None=Field(default=None,ge=0)
    notes:str|None=Field(default=None,max_length=5000)

class CanaryProgressRequest(BaseModel):
    model_config=ConfigDict(str_strip_whitespace=True,extra="forbid")
    canary_run_id:str=Field(min_length=1,max_length=160)
    target_percent:int=Field(ge=1,le=100)
