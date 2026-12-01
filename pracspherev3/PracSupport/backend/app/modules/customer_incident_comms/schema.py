from pydantic import BaseModel, ConfigDict, Field


class CustomerIncidentMessageCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    major_incident_id: str = Field(min_length=1, max_length=120)
    audience: str = Field(default="affected_customers", max_length=120)
    subject: str = Field(min_length=2, max_length=500)
    message: str = Field(min_length=2, max_length=20000)
    channel: str = Field(default="portal", max_length=80)