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


class TimesheetHrStatus(BaseModel):
    hr_status_id: uuid.UUID | None = None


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
    hr_status_id: uuid.UUID | None = None
    staff: TimesheetPersonRef | None = None
    approver: TimesheetPersonRef | None = None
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
    audit_grade_id: uuid.UUID | None = None
    audit_grade: str | None = None
    default_approver_id: uuid.UUID | None = None
    default_approver: str | None = None


class TimesheetAccessOut(BaseModel):
    """What the login may do in Job Management beyond its own timesheet."""

    own_staff_id: uuid.UUID | None = None
    can_view_team: bool = False
    can_review_team: bool = False
    staff: list[MyTimesheetStaff] = Field(default_factory=list)


class MyTimesheetOut(BaseModel):
    staff: MyTimesheetStaff
    standard_day_hours: float
    entries: list[TimesheetEntryOut]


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
