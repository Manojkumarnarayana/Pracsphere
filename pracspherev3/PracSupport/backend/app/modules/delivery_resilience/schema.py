from pydantic import BaseModel,ConfigDict,Field

class CircuitBreakerProfileUpsert(BaseModel):
    model_config=ConfigDict(str_strip_whitespace=True,extra="forbid")
    key:str=Field(min_length=2,max_length=120)
    provider_key:str=Field(min_length=2,max_length=120)
    failure_threshold_percent:float=Field(default=30,ge=0,le=100)
    minimum_samples:int=Field(default=10,ge=1,le=100000)
    open_minutes:int=Field(default=10,ge=1,le=1440)
    fallback_channel:str|None=Field(default=None,max_length=80)
    active:bool=True
