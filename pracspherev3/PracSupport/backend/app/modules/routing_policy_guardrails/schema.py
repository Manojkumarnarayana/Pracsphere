from pydantic import BaseModel,ConfigDict,Field

class RoutingGuardrailProfileUpsert(BaseModel):
    model_config=ConfigDict(str_strip_whitespace=True,extra="forbid")
    key:str=Field(min_length=2,max_length=120)
    maximum_sla_breach_rate_percent:float=Field(default=15,ge=0,le=100)
    minimum_csat:float=Field(default=3.5,ge=0,le=5)
    maximum_resolution_minutes:float=Field(default=1440,gt=0)
    active:bool=True

class RoutingRollbackRequest(BaseModel):
    model_config=ConfigDict(str_strip_whitespace=True,extra="forbid")
    current_policy_key:str=Field(min_length=2,max_length=120)
    reason:str=Field(min_length=2,max_length=5000)
