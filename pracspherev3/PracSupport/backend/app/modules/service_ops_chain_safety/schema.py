from pydantic import BaseModel,ConfigDict,Field

class ChainSafetyProfileUpsert(BaseModel):
    model_config=ConfigDict(str_strip_whitespace=True,extra="forbid")
    chain_key:str=Field(min_length=2,max_length=120)
    cooldown_seconds:int=Field(default=300,ge=0,le=86400)
    deduplication_seconds:int=Field(default=600,ge=1,le=86400)
    active:bool=True
