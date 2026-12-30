import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

TimesheetStatus = Literal["draft", "submitted", "approved", "queried"]
TimesheetStatusFilter = Literal["draft", "submitted", "approved", "queried", "any"]


class TimesheetEntryInput(BaseModel):
    work_date: date
    category_id: uuid.UUID
    job_id: uuid.UUID | None = None
    activity_id: uuid.UUID | None = None
    role_id: uuid.UUID | None = None
    phase_id: uuid.UUID | None = None
    work_location_id: uuid.UUID | None = None
    normal_hours: Decimal = Field(default=Decimal("0"), ge=0, le=24, max_digits=3, decimal_places=1)
    ot_hours: Decimal = Field(default=Decimal("0"), ge=0, le=24, max_digits=3, decimal_places=1)
    description: str | None = Field(default=None, max_length=2000)


class TimesheetSubmit(BaseModel):
    date_from: date
    date_to: date


class TimesheetReviewAction(BaseModel):
    ids: list[uuid.UUID] = Field(min_length=1, max_length=500)
    note: str | None = Field(default=None, max_length=2000)


HrDecision = Literal["verified", "queried", "pending"]


class TimesheetHrAction(BaseModel):
    ids: list[uuid.UUID] = Field(min_length=1, max_length=500)
    decision: HrDecision
    note: str | None = Field(default=None, max_length=2000)


class TimesheetAlert(BaseModel):
    code: str
    message: str


class TimesheetRef(BaseModel):
    id: uuid.UUID
    label: str
    code: str | None = None
    system_key: str | None = None

    model_config = {"from_attributes": True}


class TimesheetPersonRef(BaseModel):
    id: uuid.UUID
    code: str
    full_name: str
    english_name: str | None = None

    model_config = {"from_attributes": True}


class TimesheetUserRef(BaseModel):
    id: uuid.UUID
    username: str
    full_name: str
    staff_unit_id: uuid.UUID | None = None

    model_config = {"from_attributes": True}


class TimesheetJobRef(BaseModel):
    id: uuid.UUID
    code: str
    engagement: str
    entity_category: str
    report_date: date | None = None
    client: TimesheetPersonRef | None = None

    model_config = {"from_attributes": True}


class TimesheetEntryOut(BaseModel):
    id: uuid.UUID
    staff_unit_id: uuid.UUID
    work_date: date
    category_id: uuid.UUID
    job_id: uuid.UUID | None = None
    activity_id: uuid.UUID | None = None
    role_id: uuid.UUID | None = None
    phase_id: uuid.UUID | None = None
    work_location_id: uuid.UUID | None = None
    audit_grade_id: uuid.UUID | None = None
    normal_hours: float
    ot_hours: float
    total_hours: float = 0
    is_chargeable: bool = False
    description: str | None = None
    status: TimesheetStatus
    submitted_at: datetime | None = None
    approver_unit_id: uuid.UUID | None = None
    reviewed_at: datetime | None = None
    review_note: str | None = None
    first_submitted_at: datetime | None = None
    reviewed_by_name: str | None = None
    hr_status_id: uuid.UUID | None = None
    hr_reviewed_by_name: str | None = None
    hr_reviewed_at: datetime | None = None
    hr_note: str | None = None
    entered_by_name: str | None = None
    edited_by_name: str | None = None
    submitted_by_name: str | None = None
    staff: TimesheetPersonRef | None = None
    approver: TimesheetPersonRef | None = None
    approvers: list[TimesheetPersonRef] = Field(default_factory=list)
    job: TimesheetJobRef | None = None
    category: TimesheetRef | None = None
    activity: TimesheetRef | None = None
    role: TimesheetRef | None = None
    phase: TimesheetRef | None = None
    work_location: TimesheetRef | None = None
    audit_grade: TimesheetRef | None = None
    hr_status: TimesheetRef | None = None
    reviewed_by: TimesheetUserRef | None = None
    entered_by_user_id: uuid.UUID | None = None
    entered_by: TimesheetUserRef | None = None
    alerts: list[TimesheetAlert] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class MyTimesheetStaff(BaseModel):
    id: uuid.UUID
    code: str
    full_name: str
    english_name: str | None = None
    audit_grade_id: uuid.UUID | None = None
    audit_grade: str | None = None
    default_approver_id: uuid.UUID | None = None
    default_approver: str | None = None
    approvers: list[TimesheetPersonRef] = Field(default_factory=list)


class TimesheetTeamRef(BaseModel):
    id: uuid.UUID
    name: str


class TimesheetAccessOut(BaseModel):
    """What the login may do in Job Management beyond its own timesheet."""

    own_staff_id: uuid.UUID | None = None
    can_view_team: bool = False
    can_review_team: bool = False
    can_hr_review: bool = False
    hr_can_review_own: bool = False
    # True when some visible lines belong to staff outside the login's own teams.
    sees_assigned_only: bool = False
    firm_name: str = ""
    staff: list[MyTimesheetStaff] = Field(default_factory=list)
    # People offered in report filters; wider than `staff`, which is who may be filled in for.
    report_staff: list[TimesheetPersonRef] = Field(default_factory=list)
    teams: list[TimesheetTeamRef] = Field(default_factory=list)


class MyTimesheetOut(BaseModel):
    staff: MyTimesheetStaff
    standard_day_hours: float
    entries: list[TimesheetEntryOut]
    # Work dates of queried lines outside the requested range.
    queried_elsewhere: list[date] = Field(default_factory=list)


class TimesheetReportSummary(BaseModel):
    line_count: int = 0
    total_hours: float = 0
    ot_hours: float = 0
    pie_hours: float = 0
    ep_hours: float = 0
    eqr_hours: float = 0
    manager_hours: float = 0
    staff_hours: float = 0
    alert_count: int = 0
    alert_line_count: int = 0


class TimesheetReportOut(BaseModel):
    entries: list[TimesheetEntryOut]
    summary: TimesheetReportSummary
    page: int
    page_size: int


class TimesheetEventOut(BaseModel):
    id: uuid.UUID
    entry_id: uuid.UUID
    work_date: date
    action: str
    actor_name: str
    on_behalf: bool
    self_review: bool
    note: str | None = None
    summary: str | None = None
    changes: dict[str, list[str | None]] | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


HrWeekState = Literal["missing", "waiting", "ready", "returned", "verified"]


class HrWeekOut(BaseModel):
    staff: TimesheetPersonRef
    team: str
    week_start: date
    state: HrWeekState
    total_hours: float = 0
    draft_count: int = 0
    waiting_count: int = 0
    returned_count: int = 0
    ready_count: int = 0
    verified_count: int = 0
    ready_ids: list[uuid.UUID] = Field(default_factory=list)
    can_review: bool = True


class HrReviewOut(BaseModel):
    weeks: list[HrWeekOut]


class StaffDirectoryEntry(BaseModel):
    """Firm-wide picker entry. No pay or contact details."""

    id: uuid.UUID
    code: str
    full_name: str
    english_name: str | None = None
    team_id: uuid.UUID
    team: str
    grade: str | None = None
    is_active: bool
    has_login: bool


class StaffLoginLink(BaseModel):
    staff_unit_id: uuid.UUID
    username: str
    role: str
    is_active: bool
    is_hr_reviewer: bool


class JobSettings(BaseModel):
    firm_name: str = Field(default="", max_length=255)


class TimesheetDashboardTotals(BaseModel):
    line_count: int = 0
    total_hours: float = 0
    chargeable_hours: float = 0
    pie_hours: float = 0
    ot_hours: float = 0
    utilisation: float | None = None
    alert_count: int = 0


class TimesheetDashboardStaff(BaseModel):
    staff: TimesheetPersonRef
    total_hours: float = 0
    chargeable_hours: float = 0
    ot_hours: float = 0
    training_hours: float = 0
    otl_taken_hours: float = 0
    otl_balance_hours: float = 0
    utilisation: float | None = None
    alert_count: int = 0


class TimesheetDashboardJob(BaseModel):
    job: TimesheetJobRef
    budget_hours: float | None = None
    period_hours: float = 0
    period_ot_hours: float = 0
    to_date_hours: float = 0
    remaining_hours: float | None = None
    budget_used: float | None = None
    phase_1_2_hours: float = 0
    phase_3_hours: float = 0
    phase_4_hours: float = 0
    phase_5_hours: float = 0
    phase_6_hours: float = 0


class TimesheetDashboardCategory(BaseModel):
    """Section A of the AFRC dashboard: one time category."""

    label: str
    normal_hours: float = 0
    ot_hours: float = 0
    total_hours: float = 0
    share: float | None = None
    entry_count: int = 0


class TimesheetDashboardReconciliation(BaseModel):
    """Section B: overtime, OTL, CPD and leave."""

    ot_hours: float = 0
    otl_hours: float = 0
    net_ot_hours: float = 0
    cpd_hours: float = 0
    annual_leave_hours: float = 0
    study_exam_hours: float = 0
    sick_other_hours: float = 0


class TimesheetDashboardSplit(BaseModel):
    """Sections C and D: one audit phase or engagement role, split PIE / Non-PIE."""

    label: str
    pie_hours: float = 0
    non_pie_hours: float = 0
    total_hours: float = 0
    share: float | None = None


class TimesheetDashboardOut(BaseModel):
    date_from: date
    date_to: date
    totals: TimesheetDashboardTotals
    by_category: list[TimesheetDashboardCategory]
    reconciliation: TimesheetDashboardReconciliation
    by_phase: list[TimesheetDashboardSplit]
    by_role: list[TimesheetDashboardSplit]
    leadership_ratio: float | None = None
    by_staff: list[TimesheetDashboardStaff]
    by_job: list[TimesheetDashboardJob]
    alert_lines: list[TimesheetEntryOut]
