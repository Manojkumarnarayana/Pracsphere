from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class RevenueRecognitionPolicyUpsert(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    key: str = Field(min_length=2, max_length=120)
    method: Literal["straight_line", "milestone"]
    active: bool = True


class RevenueScheduleCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    contract_id: str = Field(min_length=1, max_length=120)
    policy_key: str = Field(default="STRAIGHT-LINE", max_length=120)
    start_date: str
    end_date: str
    total_amount: float = Field(gt=0)
    currency: str = Field(default="INR", max_length=10)