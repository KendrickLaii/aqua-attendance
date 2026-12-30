"""Job Management timesheet rules: what a line must contain, AFRC alerts, and who approves.

Required fields block saving. Everything else in the AFRC template's compliance
column is returned as alerts on each line, all at once, without blocking.
"""

import uuid
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from sqlalchemy.sql import ColumnElement

from app.attendance_tz import attendance_date
from app.models.job import Job
from app.models.job_list_item import JobListItem
from app.models.staff_profile import StaffProfile
from app.models.timesheet_entry import TimesheetEntry, TimesheetEntryApprover, TimesheetEvent
from app.models.unit import Unit, UnitStatus
from app.models.user import User
from app.schemas.job import ARCHIVE_DAYS
from app.schemas.timesheet import (
    TimesheetAlert,
    TimesheetDashboardCategory,
    TimesheetDashboardJob,
    TimesheetDashboardOut,
    TimesheetDashboardReconciliation,
    TimesheetDashboardSplit,
    TimesheetDashboardStaff,
    TimesheetDashboardTotals,
    TimesheetEntryInput,
    TimesheetEntryOut,
    TimesheetPersonRef,
    TimesheetReportSummary,
)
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
    selectinload(TimesheetEntry.work_location),
    selectinload(TimesheetEntry.audit_grade),
    selectinload(TimesheetEntry.hr_status),
    selectinload(TimesheetEntry.reviewed_by),
    selectinload(TimesheetEntry.entered_by),
    selectinload(TimesheetEntry.approver_links).selectinload(TimesheetEntryApprover.approver),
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
    # Long IN lists can pass the driver's parameter limit on big reports.
    in_days = (
        TimesheetEntry.work_date.in_(days) if len(days) <= 1000
        else TimesheetEntry.work_date.between(min(days), max(days))
    )
    rows = await db.execute(
        select(TimesheetEntry.staff_unit_id, TimesheetEntry.work_date, func.sum(TimesheetEntry.normal_hours))
        .where(TimesheetEntry.staff_unit_id.in_(staff_ids), in_days)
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
        first_submitted = entry.first_submitted_at or entry.submitted_at
        submitted_on = attendance_date(first_submitted) if first_submitted else today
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
        people = {link.approver_id: link.approver for link in entry.approver_links}
        if entry.approver is not None:
            people[entry.approver.id] = entry.approver
        row.approvers = [TimesheetPersonRef.model_validate(people[i]) for i in entry.approver_ids if i in people]
        out.append(row)
    return out


ALERT_LINES_LIMIT = 200
TRAINING_CATEGORY_KEY = "nc_cpd"
OTL_ACTIVITY_KEY = "lv_otl"
# Section B of the AFRC dashboard sums these activity codes.
CPD_ACTIVITY_KEY = "nc_cpd"
ANNUAL_LEAVE_KEYS = ("lv_al",)
STUDY_EXAM_KEYS = ("lv_study", "lv_exam")
SICK_OTHER_KEYS = ("lv_sl", "lv_bl", "lv_npl")
LEADERSHIP_ROLE_KEYS = ("ep", "eqr", "manager")
# Section E groups phases 1 and 2 as "Plan".
JOB_PHASE_FIELDS = {
    "phase_1": "phase_1_2_hours",
    "phase_2": "phase_1_2_hours",
    "phase_3": "phase_3_hours",
    "phase_4": "phase_4_hours",
    "phase_5": "phase_5_hours",
    "phase_6": "phase_6_hours",
}


def _ratio(part: Decimal, whole: Decimal) -> float | None:
    return round(float(part / whole), 4) if whole else None


def _splits(
    items: list[JobListItem], sums: dict[uuid.UUID, dict[str, Decimal]]
) -> tuple[list[TimesheetDashboardSplit], Decimal]:
    """PIE / Non-PIE rows for every built-in phase or role, plus the grand total."""
    grand = sum((row["pie"] + row["non_pie"] for row in sums.values()), Decimal(0))
    rows = []
    for item in items:
        if item.system_key == "na" or (not item.is_active and item.id not in sums):
            continue
        row = sums.get(item.id, {"pie": Decimal(0), "non_pie": Decimal(0)})
        total = row["pie"] + row["non_pie"]
        rows.append(TimesheetDashboardSplit(
            label=item.label,
            pie_hours=float(row["pie"]),
            non_pie_hours=float(row["non_pie"]),
            total_hours=float(total),
            share=_ratio(total, grand),
        ))
    return rows, grand


async def build_dashboard(
    db: AsyncSession, entries: list[TimesheetEntry], date_from: date, date_to: date, include_drafts: bool
) -> TimesheetDashboardOut:
    """Totals, per-staff and per-job figures for the lines already filtered by the caller.

    Training and OTL are per person only. Job to-date hours count every line on the job,
    not just the filtered period, so budget vs actual stays meaningful.
    """
    rows = present(entries, date.today(), await daily_normal_hours(db, entries))
    totals = defaultdict(Decimal)
    alert_count = 0
    staff_rows: dict[uuid.UUID, dict] = {}
    job_rows: dict[uuid.UUID, dict] = {}
    categories: dict[uuid.UUID, dict[str, Decimal]] = {}
    phases: dict[uuid.UUID, dict[str, Decimal]] = {}
    roles: dict[uuid.UUID, dict[str, Decimal]] = {}
    recon = defaultdict(Decimal)

    for entry, row in zip(entries, rows, strict=True):
        hours = Decimal(entry.normal_hours) + Decimal(entry.ot_hours)
        ot = Decimal(entry.ot_hours)
        chargeable = row.is_chargeable
        totals["total"] += hours
        totals["ot"] += ot
        if chargeable:
            totals["chargeable"] += hours
        if entry.job is not None and entry.job.entity_category == "pie":
            totals["pie"] += hours
        alert_count += len(row.alerts)

        person = staff_rows.setdefault(
            entry.staff_unit_id, {"staff": row.staff, "sums": defaultdict(Decimal), "alerts": 0}
        )
        person["sums"]["total"] += hours
        person["sums"]["ot"] += ot
        person["alerts"] += len(row.alerts)
        if chargeable:
            person["sums"]["chargeable"] += hours
        if entry.category is not None and entry.category.system_key == TRAINING_CATEGORY_KEY:
            person["sums"]["training"] += hours
        if entry.activity is not None and entry.activity.system_key == OTL_ACTIVITY_KEY:
            person["sums"]["otl"] += hours

        category = categories.setdefault(entry.category_id, defaultdict(Decimal))
        category["normal"] += Decimal(entry.normal_hours)
        category["ot"] += ot
        category["count"] += 1

        activity_key = entry.activity.system_key if entry.activity is not None else None
        if activity_key == OTL_ACTIVITY_KEY:
            recon["otl"] += hours
        elif activity_key == CPD_ACTIVITY_KEY:
            recon["cpd"] += hours
        elif activity_key in ANNUAL_LEAVE_KEYS:
            recon["al"] += hours
        elif activity_key in STUDY_EXAM_KEYS:
            recon["study"] += hours
        elif activity_key in SICK_OTHER_KEYS:
            recon["sick"] += hours

        if entry.job is not None:
            side = "pie" if entry.job.entity_category == "pie" else "non_pie"
            if entry.phase is not None:
                phases.setdefault(entry.phase_id, defaultdict(Decimal))[side] += hours
            if entry.role is not None:
                roles.setdefault(entry.role_id, defaultdict(Decimal))[side] += hours
            job_row = job_rows.setdefault(
                entry.job_id, {"job": entry.job, "row": row.job, "period": Decimal(0), "sums": defaultdict(Decimal)}
            )
            job_row["period"] += hours
            job_row["sums"]["ot"] += ot
            field = JOB_PHASE_FIELDS.get(entry.phase.system_key if entry.phase is not None else "")
            if field is not None:
                job_row["sums"][field] += hours

    to_date: dict[uuid.UUID, Decimal] = {}
    if job_rows:
        query = (
            select(TimesheetEntry.job_id, func.sum(TimesheetEntry.normal_hours + TimesheetEntry.ot_hours))
            .where(TimesheetEntry.job_id.in_(job_rows.keys()))
            .group_by(TimesheetEntry.job_id)
        )
        if not include_drafts:
            query = query.where(TimesheetEntry.status != "draft")
        to_date = {job_id: Decimal(total or 0) for job_id, total in (await db.execute(query)).all()}

    by_staff = []
    for person in staff_rows.values():
        sums = person["sums"]
        by_staff.append(TimesheetDashboardStaff(
            staff=person["staff"],
            total_hours=float(sums["total"]),
            chargeable_hours=float(sums["chargeable"]),
            ot_hours=float(sums["ot"]),
            training_hours=float(sums["training"]),
            otl_taken_hours=float(sums["otl"]),
            otl_balance_hours=float(sums["ot"] - sums["otl"]),
            utilisation=_ratio(sums["chargeable"], sums["total"]),
            alert_count=person["alerts"],
        ))
    by_staff.sort(key=lambda item: item.staff.full_name.lower())

    by_job = []
    for job_id, item in job_rows.items():
        budget = Decimal(item["job"].budget_hours) if item["job"].budget_hours is not None else None
        done = to_date.get(job_id, item["period"])
        sums = item["sums"]
        by_job.append(TimesheetDashboardJob(
            job=item["row"],
            budget_hours=float(budget) if budget is not None else None,
            period_hours=float(item["period"]),
            period_ot_hours=float(sums["ot"]),
            to_date_hours=float(done),
            remaining_hours=float(budget - done) if budget is not None else None,
            budget_used=_ratio(done, budget) if budget is not None else None,
            **{field: float(sums[field]) for field in set(JOB_PHASE_FIELDS.values())},
        ))
    by_job.sort(key=lambda item: item.job.code.lower())

    items = list((await db.scalars(
        select(JobListItem)
        .where(JobListItem.list_key.in_(("category", "phase", "role")))
        .order_by(JobListItem.sort_order, JobListItem.label)
    )).all())
    by_category = []
    for item in items:
        if item.list_key != "category" or (not item.is_active and item.id not in categories):
            continue
        sums = categories.get(item.id, defaultdict(Decimal))
        total = sums["normal"] + sums["ot"]
        by_category.append(TimesheetDashboardCategory(
            label=item.label,
            normal_hours=float(sums["normal"]),
            ot_hours=float(sums["ot"]),
            total_hours=float(total),
            share=_ratio(total, totals["total"]),
            entry_count=int(sums["count"]),
        ))
    by_phase, _ = _splits([i for i in items if i.list_key == "phase"], phases)
    role_items = [i for i in items if i.list_key == "role"]
    by_role, role_total = _splits(role_items, roles)
    leadership = sum(
        (roles[i.id]["pie"] + roles[i.id]["non_pie"] for i in role_items
         if i.system_key in LEADERSHIP_ROLE_KEYS and i.id in roles),
        Decimal(0),
    )

    return TimesheetDashboardOut(
        date_from=date_from,
        date_to=date_to,
        totals=TimesheetDashboardTotals(
            line_count=len(entries),
            total_hours=float(totals["total"]),
            chargeable_hours=float(totals["chargeable"]),
            pie_hours=float(totals["pie"]),
            ot_hours=float(totals["ot"]),
            utilisation=_ratio(totals["chargeable"], totals["total"]),
            alert_count=alert_count,
        ),
        by_category=by_category,
        reconciliation=TimesheetDashboardReconciliation(
            ot_hours=float(totals["ot"]),
            otl_hours=float(recon["otl"]),
            net_ot_hours=float(totals["ot"] - recon["otl"]),
            cpd_hours=float(recon["cpd"]),
            annual_leave_hours=float(recon["al"]),
            study_exam_hours=float(recon["study"]),
            sick_other_hours=float(recon["sick"]),
        ),
        by_phase=by_phase,
        by_role=by_role,
        leadership_ratio=_ratio(leadership, role_total),
        by_staff=by_staff,
        by_job=by_job,
        alert_lines=[row for row in rows if row.alerts][:ALERT_LINES_LIMIT],
    )


async def usable_approvers(db: AsyncSession, ids: list[uuid.UUID], staff_id: uuid.UUID) -> list[uuid.UUID]:
    """Drop the staff member and anyone inactive or without an active login."""
    ids = [i for i in ids if i != staff_id]
    if not ids:
        return []
    usable = set((await db.scalars(
        select(Unit.id)
        .join(User, User.staff_unit_id == Unit.id)
        .where(
            Unit.id.in_(ids),
            Unit.is_active.is_(True),
            Unit.status == UnitStatus.active.value,
            User.is_active.is_(True),
        )
    )).all())
    return [i for i in ids if i in usable]


async def pick_approvers(db: AsyncSession, entry: TimesheetEntry, staff_id: uuid.UUID) -> list[uuid.UUID]:
    """Assistant or senior -> job manager; manager -> job partner; partner, EQR,
    non-chargeable, or no usable job approver -> the staff member's approvers."""
    chosen: uuid.UUID | None = None
    if entry.job_id is not None and entry.role is not None:
        job = await db.get(Job, entry.job_id)
        key = entry.role.system_key
        if job is not None and key in ("assistant", "senior", "specialist"):
            chosen = job.manager_id
        elif job is not None and key == "manager":
            chosen = job.partner_id
    if chosen is not None:
        picked = await usable_approvers(db, [chosen], staff_id)
        if picked:
            return picked
    profile = await db.get(StaffProfile, staff_id)
    return await usable_approvers(db, profile.approver_ids, staff_id) if profile else []


def assigned_to(staff_id: uuid.UUID) -> ColumnElement:
    """Lines this staff member may approve."""
    return or_(
        TimesheetEntry.approver_unit_id == staff_id,
        TimesheetEntry.id.in_(
            select(TimesheetEntryApprover.entry_id).where(TimesheetEntryApprover.approver_id == staff_id)
        ),
    )


async def claim(db: AsyncSession, entries: list[TimesheetEntry], allowed: tuple[str, ...]) -> None:
    """Lock the lines for this transaction and refuse if another request changed them first."""
    if not entries:
        return
    result = await db.execute(
        update(TimesheetEntry)
        .where(TimesheetEntry.id.in_([e.id for e in entries]), TimesheetEntry.status.in_(allowed))
        .values(updated_at=datetime.now(timezone.utc))
        .execution_options(synchronize_session=False)
    )
    if result.rowcount != len(entries):
        await db.rollback()
        raise HTTPException(status_code=409, detail="Someone else just updated these lines. Refresh and try again.")


def actor_name(user: User) -> str:
    return user.full_name or user.username


def person_name(person) -> str:
    if person is None:
        return ""
    english = (person.english_name or "").strip()
    if english and english.lower() != person.full_name.strip().lower():
        return f"{person.full_name} ({english})"
    return person.full_name


def work_code(entry: TimesheetEntry) -> str:
    if entry.job is not None:
        return entry.job.code
    return (entry.activity.code or entry.activity.label) if entry.activity is not None else ""


def snapshot(entry: TimesheetEntry) -> dict[str, str | None]:
    """Readable values of a loaded line, for the history."""
    def label(item):
        return item.label if item is not None else None

    return {
        "Work Date": entry.work_date.isoformat(),
        "Time Category": label(entry.category),
        "Engagement / Activity": work_code(entry) or None,
        "Role": label(entry.role),
        "Audit Phase": label(entry.phase),
        "Work Location": label(entry.work_location),
        "Normal Hours": f"{Decimal(entry.normal_hours):.1f}",
        "OT Hours": f"{Decimal(entry.ot_hours):.1f}",
        "Work Performed": entry.description,
    }


def record(
    db: AsyncSession,
    entry: TimesheetEntry,
    user: User,
    action: str,
    *,
    note: str | None = None,
    changes: dict | None = None,
    on_behalf: bool = False,
    self_review: bool = False,
) -> None:
    hours = Decimal(entry.normal_hours) + Decimal(entry.ot_hours)
    db.add(TimesheetEvent(
        entry_id=entry.id,
        staff_unit_id=entry.staff_unit_id,
        work_date=entry.work_date,
        action=action,
        actor_user_id=user.id,
        actor_name=actor_name(user),
        on_behalf=on_behalf,
        self_review=self_review,
        note=note,
        summary=f"{work_code(entry)} · {hours:.1f}h"[:255],
        changes=changes or None,
    ))


def clear_hr(entry: TimesheetEntry) -> None:
    entry.hr_status_id = None
    entry.hr_reviewed_by_user_id = None
    entry.hr_reviewed_by_name = None
    entry.hr_reviewed_at = None
    entry.hr_note = None


def hr_key(entry: TimesheetEntry) -> str | None:
    return entry.hr_status.system_key if entry.hr_status is not None else None


def summarize(entries: list[TimesheetEntry], alerts: dict[uuid.UUID, list[TimesheetAlert]]) -> TimesheetReportSummary:
    sums: dict[str, Decimal] = defaultdict(Decimal)
    for entry in entries:
        hours = Decimal(entry.normal_hours) + Decimal(entry.ot_hours)
        sums["total"] += hours
        sums["ot"] += Decimal(entry.ot_hours)
        if entry.job is not None and entry.job.entity_category == "pie":
            sums["pie"] += hours
        key = entry.role.system_key if entry.role is not None else None
        if key in LEADERSHIP_ROLE_KEYS:
            sums[key] += hours
        elif key in ("senior", "assistant", "specialist"):
            sums["staff"] += hours
    return TimesheetReportSummary(
        line_count=len(entries),
        total_hours=float(sums["total"]),
        ot_hours=float(sums["ot"]),
        pie_hours=float(sums["pie"]),
        ep_hours=float(sums["ep"]),
        eqr_hours=float(sums["eqr"]),
        manager_hours=float(sums["manager"]),
        staff_hours=float(sums["staff"]),
        alert_count=sum(len(alerts.get(e.id, [])) for e in entries),
        alert_line_count=sum(1 for e in entries if alerts.get(e.id)),
    )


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


# Enough to total and check a whole report.
SUMMARY_LOAD = (
    selectinload(TimesheetEntry.job),
    selectinload(TimesheetEntry.role),
    selectinload(TimesheetEntry.phase),
    selectinload(TimesheetEntry.hr_status),
)


async def load_entries(
    db: AsyncSession, *clauses, limit: int | None = None, offset: int = 0, light: bool = False
) -> list[TimesheetEntry]:
    query = (
        select(TimesheetEntry)
        .options(*(SUMMARY_LOAD if light else ENTRY_LOAD))
        .where(*clauses)
        .execution_options(populate_existing=True)
        .order_by(TimesheetEntry.work_date, TimesheetEntry.created_at, TimesheetEntry.id)
    )
    if offset:
        query = query.offset(offset)
    if limit is not None:
        query = query.limit(limit)
    result = await db.execute(query)
    return list(result.scalars().all())
