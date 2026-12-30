"""Job Management dropdown lists and their built-in starting values.

Built-in rows carry a system_key that timesheet rules and dashboards look up,
so admins may rename them but not delete, deactivate or re-parent them.
"""

import uuid

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.job_list_item import JobListItem
from app.models.unit import Unit

GRADES = (
    "Partner / Practising Director",
    "EQCR / Technical Partner",
    "Audit Director",
    "Senior Audit Manager",
    "Audit Manager",
    "Assistant Audit Manager",
    "Audit Supervisor",
    "Audit Senior",
    "Audit Assistant II",
    "Audit Assistant I",
    "Intern / Trainee",
)

# Staff with these grades see and fill in timesheets for their own team.
SUPERVISING_GRADES = GRADES[:5]

ROLES = (
    ("ep", "Engagement Partner (EP)"),
    ("eqr", "Engagement Quality Reviewer (EQR)"),
    ("manager", "Engagement Manager"),
    ("senior", "Audit Senior / In-Charge"),
    ("assistant", "Audit Assistant / Staff"),
    ("specialist", "Specialist (Tax / IT / Valuation)"),
    ("na", "N/A - Non-Chargeable"),
)

# (system_key, label, is_chargeable)
CATEGORIES = (
    ("chargeable_audit", "Chargeable - Audit & Assurance", True),
    ("chargeable_advisory", "Chargeable - Advisory / Special", True),
    ("nc_cpd", "Non-Chargeable - CPD & Training", False),
    ("nc_soqm", "Non-Chargeable - Quality Mgmt (SoQM)", False),
    ("nc_admin", "Non-Chargeable - Admin / BD", False),
    ("leave", "Leave / Public Holiday", False),
)

PHASES = (
    ("phase_1", "1 - Acceptance & Continuance"),
    ("phase_2", "2 - Planning & Risk Assessment"),
    ("phase_3", "3 - Execution / Fieldwork"),
    ("phase_4", "4 - Completion & Reporting"),
    ("phase_5", "5 - EQR Review (HKSQM 2)"),
    ("phase_6", "6 - File Assembly / Archiving (HKSA 230)"),
    ("na", "N/A - Non-Chargeable"),
)

LOCATIONS = (
    "HK Office",
    "Client Site (HK)",
    "Client Site (Mainland / Overseas)",
    "Work From Home (WFH)",
    "N/A",
)

HR_STATUSES = (
    ("verified", "Verified"),
    ("pending", "Pending"),
    ("queried", "Queried"),
)

# (code, label, category system_key)
ACTIVITIES = (
    ("NC-CPD", "CPD & Technical Audit Quality Training", "nc_cpd"),
    ("NC-SOQM", "System of Quality Management (HKSQM 1 / Monitoring)", "nc_soqm"),
    ("NC-ADMIN", "General Firm Administration & Internal Meetings", "nc_admin"),
    ("NC-BD", "Practice Development, Proposals & Client Tenders", "nc_admin"),
    ("LV-AL", "Annual Leave (AL)", "leave"),
    ("LV-OTL", "Overtime Compensation Leave (OTL)", "leave"),
    ("LV-SL", "Sick Leave (SL)", "leave"),
    ("LV-STUDY", "Study Leave (HKICPA / Professional Exam Prep)", "leave"),
    ("LV-EXAM", "Examination Leave (Professional Qualification)", "leave"),
    ("LV-BL", "Birthday Leave (BL)", "leave"),
    ("LV-NPL", "No Pay Leave (NPL)", "leave"),
    ("LV-PH", "Hong Kong Statutory / Public Holiday / Festival", "leave"),
    ("LV-TYPHOON", "Adverse Weather / Typhoon T8+ Arrangement", "leave"),
)


def _default_rows() -> list[JobListItem]:
    rows: list[JobListItem] = []

    def add(list_key: str, label: str, order: int, **extra) -> JobListItem:
        row = JobListItem(list_key=list_key, label=label, sort_order=order, **extra)
        rows.append(row)
        return row

    for order, label in enumerate(GRADES):
        add("grade", label, order, can_supervise=label in SUPERVISING_GRADES)
    for order, (key, label) in enumerate(ROLES):
        add("role", label, order, system_key=key)
    categories = {
        key: add("category", label, order, id=uuid.uuid4(), system_key=key, is_chargeable=chargeable)
        for order, (key, label, chargeable) in enumerate(CATEGORIES)
    }
    for order, (key, label) in enumerate(PHASES):
        add("phase", label, order, system_key=key)
    for order, label in enumerate(LOCATIONS):
        add("location", label, order)
    for order, (key, label) in enumerate(HR_STATUSES):
        add("hr_status", label, order, system_key=key)
    for order, (code, label, category_key) in enumerate(ACTIVITIES):
        add(
            "activity",
            label,
            order,
            code=code,
            system_key=code.lower().replace("-", "_"),
            parent_id=categories[category_key].id,
        )
    return rows


async def check_staff_job_fields(
    db: AsyncSession, staff_id: uuid.UUID | None, audit_grade_id: uuid.UUID | None, default_approver_id: uuid.UUID | None
) -> None:
    """Reject a grade that is not in the Grades list, or an approver that is not another staff."""
    if audit_grade_id is not None:
        grade = await db.get(JobListItem, audit_grade_id)
        if grade is None or grade.list_key != "grade":
            raise HTTPException(status_code=422, detail="Pick an audit grade from Lists.")
    if default_approver_id is not None:
        if default_approver_id == staff_id:
            raise HTTPException(status_code=422, detail="Staff cannot be their own approver.")
        approver = await db.get(Unit, default_approver_id)
        if approver is None or approver.unit_type != "staff":
            raise HTTPException(status_code=422, detail="The default approver must be a staff member.")


async def take_approvers(
    db: AsyncSession, staff_id: uuid.UUID, data: dict, current: list[uuid.UUID] | None = None
) -> list[uuid.UUID] | None:
    """Pop the requested approvers from profile data and check them. None = unchanged.

    `approver_ids` wins over the older single `default_approver_id`. Newly added
    approvers must be active; ones already saved may stay so other edits still save.
    """
    current = current or []
    requested = data.pop("approver_ids", None)
    has_single = "default_approver_id" in data
    single = data.pop("default_approver_id", None)
    if requested is None:
        if not has_single:
            return None
        if current and single == current[0]:
            return None
        requested = [single] if single else []
    requested = list(dict.fromkeys(requested))
    for approver_id in requested:
        await check_staff_job_fields(db, staff_id, None, approver_id)
        if approver_id in current:
            continue
        approver = await db.get(Unit, approver_id)
        if not approver.is_active or approver.status != "active":
            raise HTTPException(status_code=422, detail=f"{approver.full_name} is not active and cannot approve.")
    return requested


async def ensure_job_lists_seeded(db: AsyncSession) -> None:
    """Write the starting lists once, when the table is still empty."""
    if await db.scalar(select(func.count()).select_from(JobListItem)):
        return
    db.add_all(_default_rows())
    try:
        await db.commit()
    except IntegrityError:
        # Another request seeded the table first.
        await db.rollback()
