from pydantic import BaseModel,ConfigDict,Field

class OtlpTokenRotateRequest(BaseModel):
    model_config=ConfigDict(str_strip_whitespace=True,extra="forbid")
    token_id:str=Field(min_length=1,max_length=160)

class OtlpTokenRevokeRequest(BaseModel):
    model_config=ConfigDict(str_strip_whitespace=True,extra="forbid")
    token_id:str=Field(min_length=1,max_length=160)
    reason:str=Field(min_length=2,max_length=5000)

class OtlpSourceQuotaUpsert(BaseModel):
    model_config=ConfigDict(str_strip_whitespace=True,extra="forbid")
    profile_key:str=Field(min_length=2,max_length=120)
    source_key:str=Field(min_length=2,max_length=120)
    daily_event_quota:int=Field(default=100000,ge=1,le=100000000)
    active:bool=True
