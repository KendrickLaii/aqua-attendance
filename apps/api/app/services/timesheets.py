"""Job Management timesheet rules: what a line must contain, AFRC alerts, and who approves.

Required fields block saving. Everything else in the AFRC template's compliance
column is returned as alerts on each line, all at once, without blocking.
"""

import uuid
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.job import Job
from app.models.job_list_item import JobListItem
from app.models.staff_profile import StaffProfile
from app.models.timesheet_entry import TimesheetEntry
from app.models.user import User
from app.schemas.job import ARCHIVE_DAYS
from app.schemas.timesheet import TimesheetAlert, TimesheetEntryInput, TimesheetEntryOut
from app.services.team_access import assigned_team_ids

STANDARD_DAY_HOURS = Decimal("8")
LATE_SUBMISSION_DAYS = 10
EDITABLE_STATUSES = ("draft", "queried")

ENTRY_LOAD = (
    selectinload(TimesheetEntry.staff),
    selectinload(TimesheetEntry.approver),
    selectinload(TimesheetEntry.job).selectinload(Job.client),
    selectinload(TimesheetEntry.category),
    selectinload(TimesheetEntry.activity),
    selectinload(TimesheetEntry.role),
    selectinload(TimesheetEntry.phase),
)


def _bad(detail: str) -> HTTPException:
    return HTTPException(status_code=422, detail=detail)


async def _item(db: AsyncSession, item_id: uuid.UUID | None, list_key: str, label: str) -> JobListItem | None:
    if item_id is None:
        return None
    item = await db.get(JobListItem, item_id)
    if item is None or item.list_key != list_key:
        raise _bad(f"Pick a {label} from Lists.")
    return item


async def validate_entry(db: AsyncSession, user: User, body: TimesheetEntryInput) -> dict:
    """Check one line and return the column values to store."""
    category = await _item(db, body.category_id, "category", "time category")
    activity = await _item(db, body.activity_id, "activity", "activity code")
    role = await _item(db, body.role_id, "role", "role")
    phase = await _item(db, body.phase_id, "phase", "audit phase")
    await _item(db, body.work_location_id, "location", "work location")

    if body.normal_hours + body.ot_hours <= 0:
        raise _bad("Enter the hours worked.")
    if body.normal_hours + body.ot_hours > 24:
        raise _bad("A day has at most 24 hours.")

    description = (body.description or "").strip() or None
    values = body.model_dump()
    values["description"] = description

    if category.is_chargeable:
        if body.job_id is None:
            raise _bad("Chargeable time needs a Job.")
        job = await db.get(Job, body.job_id)
        if job is None:
            raise _bad("Job not found.")
        if job.status != "active":
            raise _bad(f"Job {job.code} is closed.")
        teams = await assigned_team_ids(db, user)
        if teams is not None and job.location_id not in teams:
            raise _bad(f"Job {job.code} is not in your team.")
        if role is None or role.system_key == "na":
            raise _bad("Pick your role on the engagement.")
        if phase is None or phase.system_key == "na":
            raise _bad("Pick the audit phase.")
        if description is None:
            raise _bad("Describe the work performed and the working paper reference.")
        values["activity_id"] = None
    else:
        if activity is None:
            raise _bad("Non-chargeable time needs an activity code.")
        if activity.parent_id != category.id:
            raise _bad(f"{activity.code} does not belong to {category.label}.")
        values["job_id"] = None
    return values


DailyHours = dict[tuple[uuid.UUID, date], Decimal]


async def daily_normal_hours(db: AsyncSession, entries: list[TimesheetEntry]) -> DailyHours:
    """Normal hours per staff and day across every line, not just the ones on screen."""
    if not entries:
        return {}
    staff_ids = {entry.staff_unit_id for entry in entries}
    days = {entry.work_date for entry in entries}
    rows = await db.execute(
        select(TimesheetEntry.staff_unit_id, TimesheetEntry.work_date, func.sum(TimesheetEntry.normal_hours))
        .where(TimesheetEntry.staff_unit_id.in_(staff_ids), TimesheetEntry.work_date.in_(days))
        .group_by(TimesheetEntry.staff_unit_id, TimesheetEntry.work_date)
    )
    return {(staff_id, day): Decimal(total or 0) for staff_id, day, total in rows.all()}


def compute_alerts(
    entries: list[TimesheetEntry], today: date, daily: DailyHours | None = None
) -> dict[uuid.UUID, list[TimesheetAlert]]:
    """AFRC checks from the template's compliance column, plus the ones it missed."""
    alerts: dict[uuid.UUID, list[TimesheetAlert]] = defaultdict(list)
    daily_normal: DailyHours = defaultdict(Decimal)
    if daily is not None:
        daily_normal.update(daily)
    else:
        for entry in entries:
            daily_normal[(entry.staff_unit_id, entry.work_date)] += Decimal(entry.normal_hours)

    for entry in entries:
        found = alerts[entry.id]
        job = entry.job
        if job is not None and job.report_date is not None:
            deadline = job.report_date + timedelta(days=ARCHIVE_DAYS)
            if entry.work_date > deadline:
                found.append(TimesheetAlert(
                    code="after_archive",
                    message=f"Work after the archiving deadline {deadline.isoformat()} (HKSA 230).",
                ))
            if entry.work_date > job.report_date:
                if entry.role is not None and entry.role.system_key == "eqr":
                    found.append(TimesheetAlert(
                        code="eqr_after_report",
                        message="EQR work after the audit report date (HKSQM 2).",
                    ))
                if entry.phase is None or entry.phase.system_key != "phase_6":
                    found.append(TimesheetAlert(
                        code="post_report_phase",
                        message="After the report date only phase 6 (file assembly) is allowed.",
                    ))
        submitted_on = entry.submitted_at.date() if entry.submitted_at else today
        if (submitted_on - entry.work_date).days > LATE_SUBMISSION_DAYS:
            found.append(TimesheetAlert(
                code="late_submission",
                message=(
                    f"Submitted more than {LATE_SUBMISSION_DAYS} days after the work date."
                    if entry.submitted_at
                    else f"Not submitted {LATE_SUBMISSION_DAYS} days after the work date."
                ),
            ))
        day_total = daily_normal[(entry.staff_unit_id, entry.work_date)]
        if day_total > STANDARD_DAY_HOURS:
            found.append(TimesheetAlert(
                code="over_standard_day",
                message=f"Normal hours this day total {day_total:g}, more than {STANDARD_DAY_HOURS:g}. Record the extra as OT.",
            ))
    return alerts


def present(entries: list[TimesheetEntry], today: date, daily: DailyHours | None = None) -> list[TimesheetEntryOut]:
    alerts = compute_alerts(entries, today, daily)
    out = []
    for entry in entries:
        row = TimesheetEntryOut.model_validate(entry)
        row.total_hours = float(Decimal(entry.normal_hours) + Decimal(entry.ot_hours))
        row.is_chargeable = bool(entry.category and entry.category.is_chargeable)
        row.alerts = alerts.get(entry.id, [])
        out.append(row)
    return out


async def pick_approver(db: AsyncSession, entry: TimesheetEntry, staff_id: uuid.UUID) -> uuid.UUID | None:
    """Assistant or senior -> job manager; manager -> job partner; partner, EQR or
    non-chargeable -> the staff member's default approver. Never the staff member."""
    profile = await db.get(StaffProfile, staff_id)
    fallback = profile.default_approver_id if profile else None
    chosen: uuid.UUID | None = None
    if entry.job_id is not None and entry.role is not None:
        job = await db.get(Job, entry.job_id)
        key = entry.role.system_key
        if job is not None and key in ("assistant", "senior", "specialist"):
            chosen = job.manager_id
        elif job is not None and key == "manager":
            chosen = job.partner_id
    if chosen is None or chosen == staff_id:
        chosen = fallback
    return None if chosen == staff_id else chosen


async def list_item_in_use(db: AsyncSession, item_id: uuid.UUID) -> bool:
    columns = (
        TimesheetEntry.category_id,
        TimesheetEntry.activity_id,
        TimesheetEntry.role_id,
        TimesheetEntry.phase_id,
        TimesheetEntry.work_location_id,
        TimesheetEntry.audit_grade_id,
        TimesheetEntry.hr_status_id,
    )
    return await db.scalar(select(TimesheetEntry.id).where(or_(*(c == item_id for c in columns))).limit(1)) is not None


async def load_entries(db: AsyncSession, *clauses, limit: int | None = None) -> list[TimesheetEntry]:
    query = (
        select(TimesheetEntry)
        .options(*ENTRY_LOAD)
        .where(*clauses)
        .execution_options(populate_existing=True)
        .order_by(TimesheetEntry.work_date, TimesheetEntry.created_at)
    )
    if limit is not None:
        query = query.limit(limit)
    result = await db.execute(query)
    return list(result.scalars().all())
