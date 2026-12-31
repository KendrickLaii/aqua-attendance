import uuid
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, HTTPException, Query, Response, status
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import or_, select
from sqlalchemy.sql import ColumnElement

from app.attendance_tz import attendance_today
from app.config import settings
from app.deps import DB, AdminOnly, CurrentUser, SuperAdminOnly, TimesheetActor
from app.models.job import Job
from app.models.job_list_item import JobListItem
from app.models.location import Location
from app.models.staff_profile import StaffApprover, StaffProfile
from app.models.timesheet_entry import JobSetting, TimesheetEntry, TimesheetEvent
from app.models.unit import Unit, UnitStatus
from app.models.user import Role, User
from app.schemas.timesheet import (
    HrReviewOut,
    HrWeekOut,
    JobSettings,
    MyTimesheetOut,
    MyTimesheetStaff,
    StaffDirectoryEntry,
    StaffLoginLink,
    TimesheetAccessOut,
    TimesheetDashboardOut,
    TimesheetEntryInput,
    TimesheetEntryOut,
    TimesheetEventOut,
    TimesheetPersonRef,
    TimesheetReportOut,
    TimesheetHrAction,
    TimesheetReviewAction,
    TimesheetStatusFilter,
    TimesheetSubmit,
    TimesheetTeamRef,
)
from app.services import audit_log as audit_svc
from app.services import timesheet_export
from app.services import timesheets as svc
from app.services.job_lists import ensure_job_lists_seeded
from app.services.team_access import assigned_team_ids, is_staff_portal, require_team, team_filter

router = APIRouter(prefix="/timesheets", tags=["job-management"])

MAX_RANGE_DAYS = 93
# Kept for browser tabs opened before paging existed; the web app uses /report.
REVIEW_LIMIT = 1000
DASHBOARD_MAX_DAYS = 366
FIRM_NAME_KEY = "firm_name"
NOT_LINKED = "Ask an admin to link your login to your staff record first."


def _is_admin(user: User) -> bool:
    return user.role in (Role.admin.value, Role.superadmin.value)


def _is_hr(user: User) -> bool:
    return user.role == Role.superadmin.value or bool(user.is_hr_reviewer)


def _require_hr(user: User) -> None:
    if not _is_hr(user):
        raise HTTPException(status_code=403, detail="Only HR reviewers can do the HR review.")


def _team_name(location: Location | None) -> str:
    return (location.name_en or location.name_zh) if location else ""


def _staff_in(teams: set[uuid.UUID] | None):
    return select(Unit.id).where(team_filter(Unit.registered_location_id, teams))


async def _my_staff(db: DB, user: User) -> Unit:
    if user.staff_unit_id is None:
        raise HTTPException(status_code=409, detail=NOT_LINKED)
    staff = await db.get(Unit, user.staff_unit_id)
    if staff is None:
        raise HTTPException(status_code=409, detail=NOT_LINKED)
    return staff


async def _supervised_team(db: DB, user: User) -> uuid.UUID | None:
    """The team a manager-grade login oversees: the team of their own staff record."""
    if user.staff_unit_id is None or is_staff_portal(user):
        return None
    staff = await db.get(Unit, user.staff_unit_id)
    profile = await db.get(StaffProfile, user.staff_unit_id)
    if staff is None or profile is None or profile.audit_grade_id is None:
        return None
    grade = await db.get(JobListItem, profile.audit_grade_id)
    if grade is None or not grade.can_supervise or not grade.is_active:
        return None
    return staff.registered_location_id


async def _admin_scope(db: DB, user: User) -> ColumnElement | None:
    """Admins see lines of staff registered in their teams; superadmin sees all."""
    teams = await assigned_team_ids(db, user)
    if teams is None:
        return None
    return TimesheetEntry.staff_unit_id.in_(_staff_in(teams))


async def _report_teams(db: DB, user: User) -> tuple[bool, set[uuid.UUID] | None]:
    """Whether the login sees whole teams in reports, and which (None = every team)."""
    if _is_hr(user):
        return True, None
    if _is_admin(user):
        return True, await assigned_team_ids(db, user)
    team = await _supervised_team(db, user)
    return (True, {team}) if team is not None else (False, set())


async def _is_approver(db: DB, user: User) -> bool:
    me = user.staff_unit_id
    if me is None or is_staff_portal(user):
        return False
    checks = (
        select(TimesheetEntry.id).where(svc.assigned_to(me)),
        select(StaffProfile.id).where(StaffProfile.default_approver_id == me),
        select(StaffApprover.staff_id).where(StaffApprover.approver_id == me),
        select(Job.id).where(or_(Job.manager_id == me, Job.partner_id == me)),
    )
    for check in checks:
        if await db.scalar(check.limit(1)) is not None:
            return True
    return False


async def _team_scope(db: DB, user: User) -> tuple[bool, ColumnElement | None]:
    """Report visibility: whole teams, plus lines assigned to this login from elsewhere."""
    allowed, teams = await _report_teams(db, user)
    if allowed and teams is None:
        return True, None
    me = user.staff_unit_id
    if allowed:
        limit = TimesheetEntry.staff_unit_id.in_(_staff_in(teams))
        return True, (or_(limit, svc.assigned_to(me)) if me is not None else limit)
    if await _is_approver(db, user):
        return True, or_(TimesheetEntry.staff_unit_id == me, svc.assigned_to(me))
    return False, None


async def _team_staff(db: DB, user: User) -> list[Unit] | None:
    """Active staff the login may open timesheets for, or None when it only has its own."""
    query = select(Unit).where(Unit.unit_type == "staff", Unit.is_active.is_(True)).order_by(Unit.full_name)
    if _is_admin(user):
        teams = await assigned_team_ids(db, user)
        limit = team_filter(Unit.registered_location_id, teams)
        if limit is not None:
            query = query.where(limit)
    else:
        team = await _supervised_team(db, user)
        if team is None:
            return None
        query = query.where(Unit.registered_location_id == team)
    return list((await db.scalars(query)).all())


async def _target_staff(db: DB, user: User, staff_unit_id: uuid.UUID | None) -> Unit:
    """The staff whose Daily Timesheet is open: the login's own, or a team member's."""
    if staff_unit_id is None or staff_unit_id == user.staff_unit_id:
        return await _my_staff(db, user)
    staff = await db.get(Unit, staff_unit_id)
    if staff is None or staff.unit_type != "staff":
        raise HTTPException(status_code=404, detail="Staff not found")
    if _is_admin(user):
        await require_team(db, user, staff.registered_location_id)
        return staff
    if await _supervised_team(db, user) != staff.registered_location_id:
        raise HTTPException(status_code=403, detail="You can only open timesheets for staff in your team.")
    return staff


def _check_range(date_from: date, date_to: date, max_days: int = MAX_RANGE_DAYS) -> None:
    if date_to < date_from:
        raise HTTPException(status_code=422, detail="The end date is before the start date.")
    if (date_to - date_from).days > max_days:
        raise HTTPException(status_code=422, detail=f"Pick at most {max_days} days.")


async def _load_one(db: DB, entry_id: uuid.UUID) -> TimesheetEntry:
    entries = await svc.load_entries(db, TimesheetEntry.id == entry_id)
    if not entries:
        raise HTTPException(status_code=404, detail="Timesheet line not found")
    return entries[0]


async def _staff_entry(db: DB, staff: Unit, entry_id: uuid.UUID) -> TimesheetEntry:
    entry = await _load_one(db, entry_id)
    if entry.staff_unit_id != staff.id:
        raise HTTPException(status_code=404, detail="Timesheet line not found")
    return entry


async def _staff_headers(db: DB, people: list[Unit]) -> list[MyTimesheetStaff]:
    """Header fields for each staff, read from Staff Management."""
    if not people:
        return []
    profiles = {
        row.id: row
        for row in (await db.scalars(select(StaffProfile).where(StaffProfile.id.in_([p.id for p in people])))).all()
    }
    grade_ids = {p.audit_grade_id for p in profiles.values() if p.audit_grade_id}
    approver_ids = {i for p in profiles.values() for i in p.approver_ids}
    grades = {
        row.id: row.label
        for row in (await db.scalars(select(JobListItem).where(JobListItem.id.in_(grade_ids)))).all()
    } if grade_ids else {}
    approvers = {
        row.id: TimesheetPersonRef.model_validate(row)
        for row in (await db.scalars(select(Unit).where(Unit.id.in_(approver_ids)))).all()
    } if approver_ids else {}
    out = []
    for person in people:
        profile = profiles.get(person.id)
        grade_id = profile.audit_grade_id if profile else None
        chosen = [approvers[i] for i in (profile.approver_ids if profile else []) if i in approvers]
        out.append(MyTimesheetStaff(
            id=person.id,
            code=person.code,
            full_name=person.full_name,
            english_name=person.english_name,
            audit_grade_id=grade_id if grade_id in grades else None,
            audit_grade=grades.get(grade_id),
            default_approver_id=chosen[0].id if chosen else None,
            default_approver=" / ".join(svc.person_name(a) for a in chosen) or None,
            approvers=chosen,
        ))
    return out


async def _present(db: DB, entries: list[TimesheetEntry]) -> list[TimesheetEntryOut]:
    return svc.present(entries, attendance_today(), await svc.daily_normal_hours(db, entries))


async def _present_ids(db: DB, ids: list[uuid.UUID]) -> list[TimesheetEntryOut]:
    return await _present(db, await svc.load_entries(db, TimesheetEntry.id.in_(ids)))


async def _firm_name(db: DB) -> str:
    row = await db.get(JobSetting, FIRM_NAME_KEY)
    return row.value if row else ""


@router.get("/access", response_model=TimesheetAccessOut)
async def timesheet_access(user: TimesheetActor, db: DB) -> TimesheetAccessOut:
    """Whose Daily Timesheet the login may open, and whether it sees team reports."""
    people = await _team_staff(db, user)
    own = await db.get(Unit, user.staff_unit_id) if user.staff_unit_id else None
    if people is None:
        people = [own] if own else []
    elif own is not None and own.id not in {p.id for p in people}:
        people = [own, *people]

    can_view, _ = await _team_scope(db, user)
    whole_teams, teams = await _report_teams(db, user)
    report_staff: list[Unit] = []
    team_rows: list[Location] = []
    if can_view:
        query = select(Unit).where(Unit.unit_type == "staff").order_by(Unit.full_name)
        team_query = select(Location).where(Location.is_active.is_(True)).order_by(Location.name_en)
        if teams is not None:
            seen = [Unit.id.in_(select(TimesheetEntry.staff_unit_id).where(svc.assigned_to(own.id)))] if own else []
            if own:
                seen.append(Unit.id == own.id)
            if whole_teams:
                seen.append(team_filter(Unit.registered_location_id, teams))
            query = query.where(or_(*seen))
            team_query = team_query.where(team_filter(Location.id, teams))
        report_staff = list((await db.scalars(query)).all())
        if _is_admin(user) or _is_hr(user):
            team_rows = list((await db.scalars(team_query)).all())

    return TimesheetAccessOut(
        own_staff_id=own.id if own else None,
        can_view_team=can_view,
        can_review_team=_is_admin(user),
        can_hr_review=_is_hr(user),
        hr_can_review_own=_is_hr(user) and bool(user.hr_can_review_own),
        sees_assigned_only=can_view and not whole_teams,
        firm_name=await _firm_name(db),
        staff=await _staff_headers(db, people),
        report_staff=[TimesheetPersonRef.model_validate(p) for p in report_staff],
        teams=[TimesheetTeamRef(id=t.id, name=_team_name(t)) for t in team_rows],
    )


@router.get("/directory", response_model=list[StaffDirectoryEntry])
async def staff_directory(_admin: AdminOnly, db: DB) -> list[StaffDirectoryEntry]:
    """Every staff member in the firm, so approvers can be picked across teams."""
    rows = await db.execute(
        select(Unit, Location, JobListItem.label, User.id)
        .join(Location, Location.id == Unit.registered_location_id)
        .outerjoin(StaffProfile, StaffProfile.id == Unit.id)
        .outerjoin(JobListItem, JobListItem.id == StaffProfile.audit_grade_id)
        .outerjoin(User, (User.staff_unit_id == Unit.id) & User.is_active.is_(True))
        .where(Unit.unit_type == "staff")
        .order_by(Unit.full_name)
    )
    return [
        StaffDirectoryEntry(
            id=person.id,
            code=person.code,
            full_name=person.full_name,
            english_name=person.english_name,
            team_id=location.id,
            team=_team_name(location),
            grade=grade,
            is_active=bool(person.is_active) and person.status == UnitStatus.active.value,
            has_login=login_id is not None,
        )
        for person, location, grade, login_id in rows.all()
    ]


@router.get("/login-links", response_model=list[StaffLoginLink])
async def staff_login_links(admin: AdminOnly, db: DB) -> list[StaffLoginLink]:
    """Which login belongs to each staff record in the admin's teams."""
    query = select(User).where(User.staff_unit_id.is_not(None))
    teams = await assigned_team_ids(db, admin)
    if teams is not None:
        query = query.where(User.staff_unit_id.in_(_staff_in(teams)))
    return [
        StaffLoginLink(
            staff_unit_id=u.staff_unit_id, username=u.username, role=u.role,
            is_active=bool(u.is_active), is_hr_reviewer=bool(u.is_hr_reviewer),
        )
        for u in (await db.scalars(query)).all()
    ]


@router.get("/settings", response_model=JobSettings)
async def get_job_settings(_user: TimesheetActor, db: DB) -> JobSettings:
    return JobSettings(firm_name=await _firm_name(db))


@router.put("/settings", response_model=JobSettings)
async def save_job_settings(body: JobSettings, admin: SuperAdminOnly, db: DB) -> JobSettings:
    value = body.firm_name.strip()
    row = await db.get(JobSetting, FIRM_NAME_KEY)
    old = row.value if row else ""
    if row is None:
        db.add(JobSetting(key=FIRM_NAME_KEY, value=value))
    else:
        row.value = value
    await db.commit()
    await audit_svc.log_audit(
        db, user_id=admin.id, action="UPDATE", table_name="job_settings",
        old_values={FIRM_NAME_KEY: old}, new_values={FIRM_NAME_KEY: value},
        description="Updated the firm name for timesheet declarations",
    )
    return JobSettings(firm_name=value)


@router.get("/mine", response_model=MyTimesheetOut)
async def my_timesheet(
    user: TimesheetActor,
    db: DB,
    date_from: date = Query(...),
    date_to: date = Query(...),
    staff_unit_id: uuid.UUID | None = None,
) -> MyTimesheetOut:
    staff = await _target_staff(db, user, staff_unit_id)
    _check_range(date_from, date_to)
    entries = await svc.load_entries(
        db,
        TimesheetEntry.staff_unit_id == staff.id,
        TimesheetEntry.work_date >= date_from,
        TimesheetEntry.work_date <= date_to,
    )
    elsewhere = (await db.scalars(
        select(TimesheetEntry.work_date)
        .where(
            TimesheetEntry.staff_unit_id == staff.id,
            TimesheetEntry.status == "queried",
            or_(TimesheetEntry.work_date < date_from, TimesheetEntry.work_date > date_to),
        )
        .order_by(TimesheetEntry.work_date)
    )).all()
    return MyTimesheetOut(
        staff=(await _staff_headers(db, [staff]))[0],
        standard_day_hours=float(svc.STANDARD_DAY_HOURS),
        entries=svc.present(entries, attendance_today()),
        queried_elsewhere=list(elsewhere),
    )


@router.post("/mine", response_model=TimesheetEntryOut, status_code=status.HTTP_201_CREATED)
async def add_my_entry(
    body: TimesheetEntryInput, user: TimesheetActor, db: DB, staff_unit_id: uuid.UUID | None = None
) -> TimesheetEntryOut:
    staff = await _target_staff(db, user, staff_unit_id)
    values = await svc.validate_entry(db, user, body)
    profile = await db.get(StaffProfile, staff.id)
    on_behalf = staff.id != user.staff_unit_id
    entry = TimesheetEntry(
        staff_unit_id=staff.id,
        audit_grade_id=profile.audit_grade_id if profile else None,
        entered_by_user_id=user.id,
        entered_by_name=svc.actor_name(user) if on_behalf else None,
        **values,
    )
    db.add(entry)
    await db.flush()
    entry_id = entry.id
    svc.record(db, await _load_one(db, entry_id), user, "created", on_behalf=on_behalf)
    await db.commit()
    return (await _present_ids(db, [entry_id]))[0]


@router.patch("/mine/{entry_id}", response_model=TimesheetEntryOut)
async def update_my_entry(
    entry_id: uuid.UUID,
    body: TimesheetEntryInput,
    user: TimesheetActor,
    db: DB,
    staff_unit_id: uuid.UUID | None = None,
) -> TimesheetEntryOut:
    staff = await _target_staff(db, user, staff_unit_id)
    entry = await _staff_entry(db, staff, entry_id)
    if entry.status not in svc.EDITABLE_STATUSES:
        raise HTTPException(status_code=409, detail="Submitted or approved lines cannot be changed.")
    values = await svc.validate_entry(db, user, body)
    before = svc.snapshot(entry)
    on_behalf = staff.id != user.staff_unit_id
    await svc.claim(db, [entry], svc.EDITABLE_STATUSES)
    for field, value in values.items():
        setattr(entry, field, value)
    profile = await db.get(StaffProfile, staff.id)
    entry.audit_grade_id = profile.audit_grade_id if profile else None
    await db.flush()
    entry = await _load_one(db, entry_id)
    after = svc.snapshot(entry)
    changes = {k: [before[k], after[k]] for k in before if before[k] != after[k]}
    if changes:
        if on_behalf:
            entry.edited_by_name = svc.actor_name(user)
        svc.record(db, entry, user, "edited", changes=changes, on_behalf=on_behalf)
    await db.commit()
    return (await _present_ids(db, [entry_id]))[0]


@router.delete("/mine/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_my_entry(
    entry_id: uuid.UUID, user: TimesheetActor, db: DB, staff_unit_id: uuid.UUID | None = None
) -> Response:
    staff = await _target_staff(db, user, staff_unit_id)
    entry = await _staff_entry(db, staff, entry_id)
    if entry.status not in svc.EDITABLE_STATUSES:
        raise HTTPException(status_code=409, detail="Submitted or approved lines cannot be deleted.")
    await svc.claim(db, [entry], svc.EDITABLE_STATUSES)
    changes = {k: [v, None] for k, v in svc.snapshot(entry).items() if v is not None}
    svc.record(db, entry, user, "deleted", changes=changes, on_behalf=staff.id != user.staff_unit_id)
    await db.delete(entry)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/mine/submit", response_model=list[TimesheetEntryOut])
async def submit_my_entries(
    body: TimesheetSubmit, user: TimesheetActor, db: DB, staff_unit_id: uuid.UUID | None = None
) -> list[TimesheetEntryOut]:
    """Submit every draft or queried line in the range."""
    staff = await _target_staff(db, user, staff_unit_id)
    _check_range(body.date_from, body.date_to)
    entries = await svc.load_entries(
        db,
        TimesheetEntry.staff_unit_id == staff.id,
        TimesheetEntry.work_date >= body.date_from,
        TimesheetEntry.work_date <= body.date_to,
        TimesheetEntry.status.in_(svc.EDITABLE_STATUSES),
    )
    if not entries:
        raise HTTPException(status_code=422, detail="Nothing to submit in this period.")
    await svc.claim(db, entries, svc.EDITABLE_STATUSES)
    now = datetime.now(timezone.utc)
    on_behalf = staff.id != user.staff_unit_id
    for entry in entries:
        again = entry.first_submitted_at is not None or entry.submitted_at is not None
        entry.status = "submitted"
        entry.first_submitted_at = entry.first_submitted_at or entry.submitted_at or now
        entry.submitted_at = now
        entry.submitted_by_name = svc.actor_name(user) if on_behalf else None
        entry.set_approvers(await svc.pick_approvers(db, entry, staff.id))
        entry.reviewed_at = None
        entry.reviewed_by_user_id = None
        entry.reviewed_by_name = None
        entry.review_note = None
        svc.clear_hr(entry)
        svc.record(db, entry, user, "resubmitted" if again else "submitted", on_behalf=on_behalf)
    ids = [entry.id for entry in entries]
    await db.commit()
    return await _present_ids(db, ids)


@router.get("/history", response_model=list[TimesheetEventOut])
async def week_history(
    user: TimesheetActor,
    db: DB,
    date_from: date = Query(...),
    date_to: date = Query(...),
    staff_unit_id: uuid.UUID | None = None,
) -> list[TimesheetEvent]:
    """History of one person's period, including lines since deleted."""
    staff = await _target_staff(db, user, staff_unit_id)
    _check_range(date_from, date_to)
    rows = await db.scalars(
        select(TimesheetEvent)
        .where(TimesheetEvent.staff_unit_id == staff.id, TimesheetEvent.work_date.between(date_from, date_to))
        .order_by(TimesheetEvent.created_at.desc())
    )
    return list(rows.all())


@router.get("/entries/{entry_id}/history", response_model=list[TimesheetEventOut])
async def entry_history(entry_id: uuid.UUID, user: TimesheetActor, db: DB) -> list[TimesheetEvent]:
    entry = await _load_one(db, entry_id)
    if entry.staff_unit_id != user.staff_unit_id:
        allowed, limit = await _team_scope(db, user)
        visible = allowed and (limit is None or await db.scalar(
            select(TimesheetEntry.id).where(TimesheetEntry.id == entry_id, limit)
        ) is not None)
        if not visible:
            raise HTTPException(status_code=404, detail="Timesheet line not found")
    rows = await db.scalars(
        select(TimesheetEvent).where(TimesheetEvent.entry_id == entry_id).order_by(TimesheetEvent.created_at.desc())
    )
    return list(rows.all())


async def _role_clauses(db: DB, role_id: uuid.UUID | None, audit_grade_id: uuid.UUID | None) -> list:
    """Filter by engagement role and by the Firm Grade saved on the line."""
    clauses = []
    if role_id is not None:
        role = await db.get(JobListItem, role_id)
        if role is not None and role.list_key == "role" and role.system_key == "na":
            # Most non-chargeable lines leave the role empty.
            clauses.append(or_(TimesheetEntry.role_id == role_id, TimesheetEntry.role_id.is_(None)))
        else:
            clauses.append(TimesheetEntry.role_id == role_id)
    if audit_grade_id is not None:
        clauses.append(TimesheetEntry.audit_grade_id == audit_grade_id)
    return clauses


async def _review_clauses(
    db: DB,
    user: User,
    scope: str,
    entry_status: str,
    date_from: date | None,
    date_to: date | None,
    staff_unit_id: uuid.UUID | None,
    role_id: uuid.UUID | None = None,
    audit_grade_id: uuid.UUID | None = None,
    location_id: uuid.UUID | None = None,
) -> list:
    clauses = await _role_clauses(db, role_id, audit_grade_id)
    if scope == "mine":
        if user.staff_unit_id is None:
            raise HTTPException(status_code=409, detail=NOT_LINKED)
        clauses.append(svc.assigned_to(user.staff_unit_id))
    elif scope == "team":
        if not _is_admin(user):
            raise HTTPException(status_code=403, detail="Only admins can review team timesheets.")
        limit = await _admin_scope(db, user)
        if limit is not None:
            clauses.append(limit)
    else:
        allowed, limit = await _team_scope(db, user)
        if not allowed:
            raise HTTPException(status_code=403, detail="Only admins and managers can see team timesheets.")
        if limit is not None:
            clauses.append(limit)
    if entry_status == "any":
        clauses.append(TimesheetEntry.status != "draft")
    else:
        clauses.append(TimesheetEntry.status == entry_status)
    if date_from is not None:
        clauses.append(TimesheetEntry.work_date >= date_from)
    if date_to is not None:
        clauses.append(TimesheetEntry.work_date <= date_to)
    if staff_unit_id is not None:
        clauses.append(TimesheetEntry.staff_unit_id == staff_unit_id)
    if location_id is not None:
        clauses.append(
            TimesheetEntry.staff_unit_id.in_(
                select(Unit.id).where(Unit.registered_location_id == location_id)
            )
        )
    return clauses


def _compliance_key(entry: TimesheetEntryOut) -> str:
    if entry.alerts:
        return "alerts"
    if entry.status == "approved" and entry.hr_status is not None and entry.hr_status.system_key == "verified":
        return "pass"
    return "pending"


def _entry_compliance(entry: TimesheetEntry, alerts: dict) -> str:
    if alerts.get(entry.id):
        return "alerts"
    hr_key = entry.hr_status.system_key if entry.hr_status is not None else None
    if entry.status == "approved" and hr_key == "verified":
        return "pass"
    return "pending"


ReviewScope = Literal["mine", "team", "all"]


@router.get("/review", response_model=list[TimesheetEntryOut])
async def review_queue(
    user: CurrentUser,
    db: DB,
    scope: ReviewScope = "mine",
    entry_status: TimesheetStatusFilter = Query(default="submitted", alias="status"),
    date_from: date | None = None,
    date_to: date | None = None,
    staff_unit_id: uuid.UUID | None = None,
) -> list[TimesheetEntryOut]:
    """mine = lines waiting for this login as approver; all = the team report."""
    clauses = await _review_clauses(db, user, scope, entry_status, date_from, date_to, staff_unit_id)
    return await _present(db, await svc.load_entries(db, *clauses, limit=REVIEW_LIMIT))


@router.get("/report", response_model=TimesheetReportOut)
async def report(
    user: CurrentUser,
    db: DB,
    scope: ReviewScope = "mine",
    entry_status: TimesheetStatusFilter = Query(default="submitted", alias="status"),
    date_from: date | None = None,
    date_to: date | None = None,
    staff_unit_id: uuid.UUID | None = None,
    role_id: uuid.UUID | None = None,
    audit_grade_id: uuid.UUID | None = None,
    location_id: uuid.UUID | None = None,
    compliance: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=100, ge=1, le=500),
) -> TimesheetReportOut:
    """One page of lines, with totals over every matching line."""
    if compliance and compliance not in {"pass", "pending", "alerts"}:
        raise HTTPException(status_code=422, detail="compliance must be pass, pending or alerts")
    clauses = await _review_clauses(
        db, user, scope, entry_status, date_from, date_to, staff_unit_id, role_id, audit_grade_id, location_id
    )
    everything = await svc.load_entries(db, *clauses, light=True)
    daily = await svc.daily_normal_hours(db, everything)
    today = attendance_today()
    alerts = svc.compute_alerts(everything, today, daily)
    if compliance:
        everything = [entry for entry in everything if _entry_compliance(entry, alerts) == compliance]
        keep = {entry.id for entry in everything}
        alerts = {entry_id: rows for entry_id, rows in alerts.items() if entry_id in keep}
    summary = svc.summarize(everything, alerts)
    last_page = max(1, -(-len(everything) // page_size))
    page = min(page, last_page)
    ids = [e.id for e in everything[(page - 1) * page_size: page * page_size]]
    entries = await svc.load_entries(db, TimesheetEntry.id.in_(ids)) if ids else []
    return TimesheetReportOut(entries=svc.present(entries, today, daily), summary=summary, page=page, page_size=page_size)


@router.delete("/report/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_report_entry(entry_id: uuid.UUID, user: SuperAdminOnly, db: DB) -> Response:
    """Remove a line that was approved by mistake. History keeps the deletion."""
    entry = await _load_one(db, entry_id)
    changes = {k: [v, None] for k, v in svc.snapshot(entry).items() if v is not None}
    svc.record(db, entry, user, "deleted", changes=changes)
    await db.delete(entry)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/report/export")
async def export_report(
    user: CurrentUser,
    db: DB,
    scope: ReviewScope = "all",
    entry_status: TimesheetStatusFilter = Query(default="any", alias="status"),
    date_from: date | None = None,
    date_to: date | None = None,
    staff_unit_id: uuid.UUID | None = None,
    role_id: uuid.UUID | None = None,
    audit_grade_id: uuid.UUID | None = None,
    location_id: uuid.UUID | None = None,
    compliance: str | None = None,
) -> Response:
    if compliance and compliance not in {"pass", "pending", "alerts"}:
        raise HTTPException(status_code=422, detail="compliance must be pass, pending or alerts")
    clauses = await _review_clauses(
        db, user, scope, entry_status, date_from, date_to, staff_unit_id, role_id, audit_grade_id, location_id
    )
    entries = await svc.load_entries(db, *clauses, limit=settings.CSV_EXPORT_MAX_ROWS + 1)
    if len(entries) > settings.CSV_EXPORT_MAX_ROWS:
        raise HTTPException(status_code=422, detail="Too many lines to export. Pick a shorter period.")
    presented = await _present(db, entries)
    if compliance:
        presented = [row for row in presented if _compliance_key(row) == compliance]
    content = await run_in_threadpool(timesheet_export.build_workbook, presented)
    await audit_svc.log_audit(
        db, user_id=user.id, action="EXPORT", table_name="timesheet_entries",
        description=f"Exported {len(entries)} timesheet lines ({date_from or 'start'} to {date_to or 'end'})",
    )
    name = f"timesheets_{date_from or 'all'}_{date_to or 'all'}.xlsx"
    return Response(
        content=content,
        media_type=timesheet_export.XLSX_MEDIA_TYPE,
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )


async def _reviewable(
    db: DB, user: User, ids: list[uuid.UUID], expected: str = "submitted"
) -> list[TimesheetEntry]:
    """The approver reviews their lines; an admin may also review any line in their teams."""
    entries = await svc.load_entries(db, TimesheetEntry.id.in_(ids))
    if len(entries) != len(set(ids)):
        raise HTTPException(status_code=404, detail="Some timesheet lines were not found")
    allowed_by_team: set[uuid.UUID] = set()
    if _is_admin(user):
        query = select(TimesheetEntry.id).where(TimesheetEntry.id.in_(ids))
        admin_limit = await _admin_scope(db, user)
        if admin_limit is not None:
            query = query.where(admin_limit)
        allowed_by_team = set((await db.scalars(query)).all())
    for entry in entries:
        if user.staff_unit_id is not None and entry.staff_unit_id == user.staff_unit_id:
            raise HTTPException(status_code=403, detail="You cannot review your own timesheet.")
        is_approver = user.staff_unit_id is not None and user.staff_unit_id in entry.approver_ids
        if not is_approver and entry.id not in allowed_by_team:
            raise HTTPException(status_code=403, detail="You are not the approver for some of these lines.")
        if entry.status != expected:
            detail = (
                "Only approved lines can be reopened." if expected == "approved"
                else "Only submitted lines can be approved or queried. Someone else may have reviewed them."
            )
            raise HTTPException(status_code=409, detail=detail)
    await svc.claim(db, entries, (expected,))
    return entries


async def _finish_review(
    db: DB, user: User, body: TimesheetReviewAction, new_status: str, note: str | None, action: str
) -> list[TimesheetEntryOut]:
    entries = await _reviewable(db, user, body.ids, "approved" if action == "reopened" else "submitted")
    now = datetime.now(timezone.utc)
    for entry in entries:
        entry.status = new_status
        entry.reviewed_by_user_id = user.id
        entry.reviewed_by_name = svc.actor_name(user)
        entry.reviewed_at = now
        entry.review_note = note
        svc.clear_hr(entry)
        svc.record(db, entry, user, action, note=note)
    await db.commit()
    return await _present_ids(db, body.ids)


@router.post("/review/approve", response_model=list[TimesheetEntryOut])
async def approve_entries(body: TimesheetReviewAction, user: CurrentUser, db: DB) -> list[TimesheetEntryOut]:
    return await _finish_review(db, user, body, "approved", (body.note or "").strip() or None, "approved")


@router.post("/review/query", response_model=list[TimesheetEntryOut])
async def query_entries(body: TimesheetReviewAction, user: CurrentUser, db: DB) -> list[TimesheetEntryOut]:
    note = (body.note or "").strip()
    if not note:
        raise HTTPException(status_code=422, detail="Say what needs to change.")
    return await _finish_review(db, user, body, "queried", note, "queried")


@router.post("/review/reopen", response_model=list[TimesheetEntryOut])
async def reopen_entries(body: TimesheetReviewAction, user: CurrentUser, db: DB) -> list[TimesheetEntryOut]:
    """Send approved lines back to the staff member for correction."""
    note = (body.note or "").strip()
    if not note:
        raise HTTPException(status_code=422, detail="Say why these lines are reopened.")
    return await _finish_review(db, user, body, "queried", note, "reopened")


def _monday(day: date) -> date:
    return day - timedelta(days=day.weekday())


def _may_hr_review(user: User, staff_id: uuid.UUID) -> bool:
    return staff_id != user.staff_unit_id or bool(user.hr_can_review_own)


@router.get("/hr/weeks", response_model=HrReviewOut)
async def hr_weeks(
    user: CurrentUser,
    db: DB,
    date_from: date = Query(...),
    date_to: date = Query(...),
    location_id: uuid.UUID | None = None,
    staff_unit_id: uuid.UUID | None = None,
    audit_grade_id: uuid.UUID | None = None,
) -> HrReviewOut:
    """One row per staff member and week, including weeks with nothing submitted."""
    _require_hr(user)
    _check_range(date_from, date_to)
    start = _monday(date_from)
    end = _monday(date_to) + timedelta(days=6)

    query = (
        select(Unit, Location, StaffProfile.requires_timesheet)
        .join(Location, Location.id == Unit.registered_location_id)
        .outerjoin(StaffProfile, StaffProfile.id == Unit.id)
        .where(Unit.unit_type == "staff")
        .order_by(Unit.full_name)
    )
    if location_id is not None:
        query = query.where(Unit.registered_location_id == location_id)
    if staff_unit_id is not None:
        query = query.where(Unit.id == staff_unit_id)
    clauses = [TimesheetEntry.work_date.between(start, end)]
    if audit_grade_id is not None:
        # Whole weeks per person, so this uses the current grade.
        query = query.where(StaffProfile.audit_grade_id == audit_grade_id)
        clauses.append(TimesheetEntry.staff_unit_id.in_(
            select(StaffProfile.id).where(StaffProfile.audit_grade_id == audit_grade_id)
        ))
    people = (await db.execute(query)).all()
    if location_id is not None:
        clauses.append(TimesheetEntry.staff_unit_id.in_(_staff_in({location_id})))
    if staff_unit_id is not None:
        clauses.append(TimesheetEntry.staff_unit_id == staff_unit_id)
    grouped: dict[tuple[uuid.UUID, date], list[TimesheetEntry]] = defaultdict(list)
    for entry in await svc.load_entries(db, *clauses, light=True):
        grouped[(entry.staff_unit_id, _monday(entry.work_date))].append(entry)

    weeks = [start + timedelta(days=7 * i) for i in range(((end - start).days + 1) // 7)]
    today = attendance_today()
    out = []
    for person, location, required in people:
        expected = required is not False and person.is_active and person.status == UnitStatus.active.value
        for week in weeks:
            lines = grouped.get((person.id, week), [])
            sent = [e for e in lines if e.status != "draft"]
            if not sent:
                employed = (person.start_date is None or person.start_date <= week + timedelta(days=6)) and (
                    person.exit_date is None or person.exit_date >= week
                )
                if not (expected and employed and week <= today):
                    continue
            ready = [e.id for e in sent if e.status == "approved" and svc.hr_key(e) != "verified"]
            verified = sum(1 for e in sent if e.status == "approved" and svc.hr_key(e) == "verified")
            waiting = sum(1 for e in sent if e.status == "submitted")
            returned = sum(1 for e in sent if e.status == "queried")
            if not sent:
                state = "missing"
            elif ready:
                state = "ready"
            elif returned:
                state = "returned"
            elif waiting:
                state = "waiting"
            else:
                state = "verified"
            out.append(HrWeekOut(
                staff=TimesheetPersonRef.model_validate(person),
                team=_team_name(location),
                week_start=week,
                state=state,
                total_hours=float(sum((Decimal(e.normal_hours) + Decimal(e.ot_hours) for e in sent), Decimal(0))),
                draft_count=len(lines) - len(sent),
                waiting_count=waiting,
                returned_count=returned,
                ready_count=len(ready),
                verified_count=verified,
                ready_ids=ready,
                can_review=_may_hr_review(user, person.id),
            ))
    return HrReviewOut(weeks=out)


@router.post("/hr/review", response_model=list[TimesheetEntryOut])
async def hr_review(body: TimesheetHrAction, user: CurrentUser, db: DB) -> list[TimesheetEntryOut]:
    """Verify approved lines, send them back to the staff member, or undo a verification."""
    _require_hr(user)
    note = (body.note or "").strip() or None
    if body.decision == "queried" and not note:
        raise HTTPException(status_code=422, detail="Say what needs to change.")
    await ensure_job_lists_seeded(db)
    entries = await svc.load_entries(db, TimesheetEntry.id.in_(body.ids))
    if len(entries) != len(set(body.ids)):
        raise HTTPException(status_code=404, detail="Some timesheet lines were not found")
    for entry in entries:
        if not _may_hr_review(user, entry.staff_unit_id):
            raise HTTPException(status_code=403, detail="You cannot do the HR review of your own timesheet.")
        if entry.status != "approved":
            raise HTTPException(status_code=409, detail="Only approved lines can be reviewed by HR.")
    await svc.claim(db, entries, ("approved",))
    status_id = await db.scalar(
        select(JobListItem.id).where(JobListItem.list_key == "hr_status", JobListItem.system_key == body.decision)
    )
    now = datetime.now(timezone.utc)
    for entry in entries:
        svc.clear_hr(entry)
        if body.decision != "pending":
            entry.hr_status_id = status_id
            entry.hr_reviewed_by_user_id = user.id
            entry.hr_reviewed_by_name = svc.actor_name(user)
            entry.hr_reviewed_at = now
            entry.hr_note = note
        if body.decision == "queried":
            entry.status = "queried"
        svc.record(
            db, entry, user, f"hr_{body.decision}", note=note, self_review=entry.staff_unit_id == user.staff_unit_id
        )
    await db.commit()
    return await _present_ids(db, body.ids)


@router.get("/dashboard", response_model=TimesheetDashboardOut)
async def dashboard(
    user: TimesheetActor,
    db: DB,
    date_from: date = Query(...),
    date_to: date = Query(...),
    location_id: uuid.UUID | None = None,
    staff_unit_id: uuid.UUID | None = None,
    job_id: uuid.UUID | None = None,
    role_id: uuid.UUID | None = None,
    audit_grade_id: uuid.UUID | None = None,
    include_drafts: bool = False,
) -> TimesheetDashboardOut:
    """Admins, HR and managers see staff in their teams; approvers also see lines
    assigned to them; everyone else sees only their own lines."""
    _check_range(date_from, date_to, DASHBOARD_MAX_DAYS)
    clauses = [TimesheetEntry.work_date >= date_from, TimesheetEntry.work_date <= date_to]
    allowed, limit = await _team_scope(db, user)
    if allowed:
        if limit is not None:
            clauses.append(limit)
        if location_id is not None and (_is_admin(user) or _is_hr(user)):
            if not _is_hr(user):
                await require_team(db, user, location_id)
            clauses.append(TimesheetEntry.staff_unit_id.in_(_staff_in({location_id})))
        if staff_unit_id is not None:
            clauses.append(TimesheetEntry.staff_unit_id == staff_unit_id)
    else:
        staff = await _my_staff(db, user)
        clauses.append(TimesheetEntry.staff_unit_id == staff.id)
    if job_id is not None:
        clauses.append(TimesheetEntry.job_id == job_id)
    clauses.extend(await _role_clauses(db, role_id, audit_grade_id))
    if not include_drafts:
        clauses.append(TimesheetEntry.status != "draft")
    entries = await svc.load_entries(db, *clauses)
    return await svc.build_dashboard(db, entries, date_from, date_to, include_drafts)
