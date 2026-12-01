from datetime import datetime
from typing import Any
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


ProblemState = Literal[
    "new",
    "investigating",
    "known_error",
    "resolved",
    "closed",
]


class ProblemCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    short_description: str = Field(min_length=3, max_length=500)
    description: str | None = Field(default=None, max_length=30000)
    priority: int = Field(default=3, ge=1, le=4)
    owner_user_id: str | None = Field(default=None, max_length=100)
    assignment_group: str | None = Field(default=None, max_length=150)
    ci_keys: list[str] = Field(default_factory=list)
    incident_numbers: list[str] = Field(default_factory=list)


class ProblemUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    state: ProblemState | None = None
    short_description: str | None = Field(default=None, min_length=3, max_length=500)
    description: str | None = Field(default=None, max_length=30000)
    root_cause: str | None = Field(default=None, max_length=30000)
    workaround: str | None = Field(default=None, max_length=30000)
    owner_user_id: str | None = Field(default=None, max_length=100)
    assignment_group: str | None = Field(default=None, max_length=150)


class ProblemResponse(BaseModel):
    # Defaults everywhere a field can be absent on older/partial
    # documents: one malformed problem must never 500 the listing
    # (bit us repeatedly before DB08).
    id: str
    number: str
    short_description: str = ""
    description: str | None = None
    state: ProblemState
    priority: int = 3
    owner_user_id: str | None = None
    assignment_group: str | None = None
    ci_keys: list[str] = Field(default_factory=list)
    incident_numbers: list[str] = Field(default_factory=list)
    root_cause: str | None = None
    workaround: str | None = None
    created_by: str = "unknown"
    created_at: datetime
    updated_at: datetime


class ProblemListResponse(BaseModel):
    items: list[ProblemResponse]
    total: int


class KnownErrorCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    problem_number: str
    title: str = Field(min_length=3, max_length=500)
    symptoms: str = Field(min_length=3, max_length=30000)
    root_cause: str | None = Field(default=None, max_length=30000)
    workaround: str = Field(min_length=3, max_length=30000)
    ci_keys: list[str] = Field(default_factory=list)
    active: bool = True


class KnownErrorUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    title: str | None = Field(default=None, min_length=3, max_length=500)
    symptoms: str | None = Field(default=None, min_length=3, max_length=30000)
    root_cause: str | None = Field(default=None, max_length=30000)
    workaround: str | None = Field(default=None, min_length=3, max_length=30000)
    ci_keys: list[str] | None = None
    active: bool | None = None


class KnownErrorResponse(BaseModel):
    # Same tolerance as ProblemResponse: partial/legacy documents must
    # never 500 the listing.
    id: str
    number: str
    problem_number: str = ""
    title: str = ""
    symptoms: str = ""
    root_cause: str | None = None
    workaround: str = ""
    ci_keys: list[str] = Field(default_factory=list)
    active: bool = True
    created_by: str = "unknown"
    created_at: datetime
    updated_at: datetime


class KnownErrorListResponse(BaseModel):
    items: list[KnownErrorResponse]
    total: int

# ------------------------------------------------------------------
# Batch C: full problem management lifecycle
# ------------------------------------------------------------------

# Lifecycle states. "investigating" is the legacy Batch-14 spelling
# and is treated as under_investigation everywhere.
FULL_PROBLEM_STATES = [
    "new",
    "investigating",
    "under_investigation",
    "root_cause_identified",
    "known_error",
    "fix_planned",
    "monitoring",
    "resolved",
    "closed",
    "cancelled",
]


RootCauseCategory = Literal[
    "software_defect",
    "configuration",
    "deployment",
    "infrastructure",
    "database",
    "network",
    "integration",
    "capacity",
    "security_control",
    "human_error",
    "process_failure",
    "third_party",
    "unknown",
]


RcaMethod = Literal[
    "5_whys",
    "fishbone",
    "timeline_analysis",
    "fault_tree",
    "other",
]


class FiveWhysEntry(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    question: str = Field(min_length=1, max_length=500)
    answer: str = Field(default="", max_length=2000)


class ProblemCreateFull(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    title: str = Field(min_length=3, max_length=500)
    description: str | None = Field(default=None, max_length=30000)
    priority: int = Field(default=3, ge=1, le=4)
    impact: int | None = Field(default=None, ge=1, le=3)
    urgency: int | None = Field(default=None, ge=1, le=3)
    service: str | None = Field(default=None, max_length=200)
    category: str | None = Field(default=None, max_length=100)
    subcategory: str | None = Field(default=None, max_length=100)
    owner_user_id: str | None = Field(default=None, max_length=100)
    assignment_group: str | None = Field(default=None, max_length=200)
    business_impact: str | None = Field(default=None, max_length=10000)
    symptoms: str | None = Field(default=None, max_length=30000)
    scope: str | None = Field(default=None, max_length=10000)
    investigation_notes: str | None = Field(default=None, max_length=30000)
    detected_at: datetime | None = None
    incident_numbers: list[str] = Field(default_factory=list, max_length=100)


class ProblemInvestigationUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    title: str | None = Field(default=None, min_length=3, max_length=500)
    description: str | None = Field(default=None, max_length=30000)
    priority: int | None = Field(default=None, ge=1, le=4)
    impact: int | None = Field(default=None, ge=1, le=3)
    urgency: int | None = Field(default=None, ge=1, le=3)
    service: str | None = Field(default=None, max_length=200)
    category: str | None = Field(default=None, max_length=100)
    subcategory: str | None = Field(default=None, max_length=100)
    business_impact: str | None = Field(default=None, max_length=10000)
    symptoms: str | None = Field(default=None, max_length=30000)
    scope: str | None = Field(default=None, max_length=10000)
    suspected_cause: str | None = Field(default=None, max_length=10000)
    investigation_notes: str | None = Field(default=None, max_length=30000)

    # Root cause analysis
    root_cause: str | None = Field(default=None, max_length=30000)
    root_cause_category: RootCauseCategory | None = None
    rca_method: RcaMethod | None = None
    rca_details: str | None = Field(default=None, max_length=30000)
    contributing_factors: list[str] | None = Field(
        default=None, max_length=20
    )
    five_whys: list[FiveWhysEntry] | None = Field(default=None, max_length=7)
    detection_gap: str | None = Field(default=None, max_length=10000)
    corrective_action: str | None = Field(default=None, max_length=10000)
    preventive_action: str | None = Field(default=None, max_length=10000)

    # Workaround (internal)
    workaround: str | None = Field(default=None, max_length=30000)
    workaround_steps: str | None = Field(default=None, max_length=30000)
    workaround_risk: str | None = Field(default=None, max_length=10000)
    workaround_verified: bool | None = None

    # Permanent fix
    permanent_fix: str | None = Field(default=None, max_length=30000)

    # Known error summary (shown on the known-errors board)
    known_error_summary: str | None = Field(default=None, max_length=2000)


class ProblemStatusChange(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    state: Literal[
        "new",
        "under_investigation",
        "root_cause_identified",
        "known_error",
        "fix_planned",
        "monitoring",
        "resolved",
        "closed",
        "cancelled",
    ]
    # False un-records the step (correction / reopening). Never locked.
    completed: bool = True
    note: str | None = Field(default=None, max_length=10000)

    # Required by resolve validation
    resolution_summary: str | None = Field(default=None, max_length=10000)
    verification_method: str | None = Field(default=None, max_length=10000)
    residual_risk: str | None = Field(default=None, max_length=10000)


class ProblemAssign(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    owner_user_id: str | None = Field(default=None, max_length=100)
    assignment_group: str | None = Field(default=None, max_length=200)
    reason: str | None = Field(default=None, max_length=2000)


class ProblemCommentCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    body: str = Field(min_length=1, max_length=10000)


class ProblemLinkRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    target_numbers: list[str] = Field(min_length=1, max_length=50)


class KnownErrorMark(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    root_cause: str | None = Field(default=None, max_length=30000)
    known_error_summary: str | None = Field(default=None, max_length=2000)
    workaround: str | None = Field(default=None, max_length=30000)


class KnownIssuePublish(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    public_title: str = Field(min_length=3, max_length=500)
    public_summary: str = Field(min_length=3, max_length=5000)
    public_workaround: str | None = Field(default=None, max_length=10000)
    service: str | None = Field(default=None, max_length=200)


class ProblemResolve(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    resolution_summary: str = Field(min_length=3, max_length=10000)
    permanent_fix: str | None = Field(default=None, max_length=30000)
    verification_method: str | None = Field(default=None, max_length=10000)
    residual_risk: str | None = Field(default=None, max_length=10000)


class ProblemReopen(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    reason: str = Field(min_length=3, max_length=2000)


class ProblemFromIncidents(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    incident_numbers: list[str] = Field(min_length=1, max_length=100)
    title: str | None = Field(default=None, min_length=3, max_length=500)
    description: str | None = Field(default=None, max_length=30000)
    priority: int | None = Field(default=None, ge=1, le=4)
    service: str | None = Field(default=None, max_length=200)
    category: str | None = Field(default=None, max_length=100)
    owner_user_id: str | None = Field(default=None, max_length=100)
    assignment_group: str | None = Field(default=None, max_length=200)


class LinkedRecordSummary(BaseModel):
    number: str
    request_type: str = "incident"
    short_description: str = ""
    state: str = ""
    priority: int | None = None
    requester_name: str | None = None
    updated_at: datetime | None = None


class ProblemFull(BaseModel):
    """Full problem payload; superset of the legacy ProblemResponse.

    Defaults on every field partial/legacy documents may lack — one
    malformed problem must never 500 a listing."""

    id: str
    number: str
    title: str = ""
    short_description: str = ""
    description: str | None = None
    state: str = "new"
    priority: int = 3
    impact: int | None = None
    urgency: int | None = None
    service: str | None = None
    category: str | None = None
    subcategory: str | None = None
    owner_user_id: str | None = None
    owner_name: str | None = None
    assignment_group: str | None = None
    ci_keys: list[str] = Field(default_factory=list)

    business_impact: str | None = None
    symptoms: str | None = None
    scope: str | None = None
    suspected_cause: str | None = None
    investigation_notes: str | None = None

    root_cause: str | None = None
    root_cause_category: str | None = None
    rca_method: str | None = None
    rca_details: str | None = None
    contributing_factors: list[str] = Field(default_factory=list)
    five_whys: list[dict[str, Any]] = Field(default_factory=list)
    detection_gap: str | None = None
    corrective_action: str | None = None
    preventive_action: str | None = None

    workaround: str | None = None
    workaround_steps: str | None = None
    workaround_risk: str | None = None
    workaround_verified_at: datetime | None = None
    workaround_verified_by_name: str | None = None

    permanent_fix: str | None = None
    fix_status: str = "none"

    known_error: bool = False
    known_error_summary: str | None = None
    known_error_at: datetime | None = None

    known_error_number: str | None = None
    published_at: datetime | None = None
    public_title: str | None = None
    public_summary: str | None = None
    public_workaround: str | None = None

    incident_numbers: list[str] = Field(default_factory=list)
    bug_numbers: list[str] = Field(default_factory=list)
    change_numbers: list[str] = Field(default_factory=list)
    open_incident_count: int = 0

    resolution_summary: str | None = None
    verification_method: str | None = None
    residual_risk: str | None = None

    detected_at: datetime | None = None
    investigation_started_at: datetime | None = None
    root_cause_identified_at: datetime | None = None
    resolved_at: datetime | None = None
    closed_at: datetime | None = None
    reopened_at: datetime | None = None
    reopen_reason: str | None = None

    # Linked-work-item counts from the DB04 bridge (DB08):
    # {total, active, blocked, done, keys}.
    engineering: dict[str, Any] | None = None

    created_by: str | None = None
    created_at: datetime
    updated_at: datetime


class ProblemFullListResponse(BaseModel):
    items: list[ProblemFull]
    total: int
    skip: int = 0
    limit: int = 25


class EngineeringLinkCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    work_item_key: str = Field(min_length=3, max_length=40)
    link_type: Literal["fixes", "relates_to", "caused_by"] = "fixes"


class ProblemDetailResponse(BaseModel):
    problem: ProblemFull
    incidents: list[LinkedRecordSummary] = Field(default_factory=list)
    bugs: list[LinkedRecordSummary] = Field(default_factory=list)
    changes: list[LinkedRecordSummary] = Field(default_factory=list)
    allowed_transitions: list[str] = Field(default_factory=list)
    lifecycle: dict[str, Any] = Field(default_factory=dict)
    # Full linked engineering items + derived aggregate status.
    engineering: dict[str, Any] = Field(default_factory=dict)


class ProblemOverviewResponse(BaseModel):
    open_problems: int
    under_investigation: int
    known_errors: int
    high_priority: int
    without_owner: int
    without_workaround: int
    awaiting_fix: int
    monitoring: int
    resolved_this_week: int
