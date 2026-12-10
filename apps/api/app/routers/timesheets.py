import uuid
from datetime import date, datetime, timezone
from typing import Literal

from fastapi import APIRouter, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.sql import ColumnElement

from app.deps import DB, AdminOnly, CurrentUser
from app.models.job_list_item import JobListItem
from app.models.staff_profile import StaffProfile
from app.models.timesheet_entry import TimesheetEntry
from app.models.unit import Unit
from app.models.user import Role, User
from app.schemas.timesheet import (
    MyTimesheetOut,
    MyTimesheetStaff,
    TimesheetAccessOut,
    TimesheetDashboardOut,
    TimesheetEntryInput,
    TimesheetEntryOut,
    TimesheetHrStatus,
    TimesheetReviewAction,
    TimesheetStatusFilter,
    TimesheetSubmit,
)
from app.services import timesheets as svc
from app.services.team_access import assigned_team_ids, require_team, team_filter

router = APIRouter(prefix="/timesheets", tags=["job-management"])

MAX_RANGE_DAYS = 93
REVIEW_LIMIT = 1000
DASHBOARD_MAX_DAYS = 366
NOT_LINKED = "Ask an admin to link your login to your staff record first."


def _is_admin(user: User) -> bool:
    return user.role in (Role.admin.value, Role.superadmin.value)


async def _my_staff(db: DB, user: User) -> Unit:
    if user.staff_unit_id is None:
        raise HTTPException(status_code=409, detail=NOT_LINKED)
    staff = await db.get(Unit, user.staff_unit_id)
    if staff is None:
        raise HTTPException(status_code=409, detail=NOT_LINKED)
    return staff


async def _supervised_team(db: DB, user: User) -> uuid.UUID | None:
    """The team a manager-grade login oversees: the team of their own staff record."""
    if user.staff_unit_id is None:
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
    staff_in_teams = select(Unit.id).where(team_filter(Unit.registered_location_id, teams))
    return TimesheetEntry.staff_unit_id.in_(staff_in_teams)


async def _team_scope(db: DB, user: User) -> tuple[bool, ColumnElement | None]:
    """Whether the login sees team timesheets, and the clause that limits them (None = every team)."""
    if _is_admin(user):
        return True, await _admin_scope(db, user)
    team = await _supervised_team(db, user)
    if team is None:
        return False, None
    return True, TimesheetEntry.staff_unit_id.in_(select(Unit.id).where(Unit.registered_location_id == team))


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


def _check_range(date_from: date, date_to: date) -> None:
    if date_to < date_from:
        raise HTTPException(status_code=422, detail="The end date is before the start date.")
    if (date_to - date_from).days > MAX_RANGE_DAYS:
        raise HTTPException(status_code=422, detail=f"Pick at most {MAX_RANGE_DAYS} days.")


async def _staff_entry(db: DB, staff: Unit, entry_id: uuid.UUID) -> TimesheetEntry:
    entries = await svc.load_entries(db, TimesheetEntry.id == entry_id)
    if not entries or entries[0].staff_unit_id != staff.id:
        raise HTTPException(status_code=404, detail="Timesheet line not found")
    return entries[0]


async def _staff_headers(db: DB, people: list[Unit]) -> list[MyTimesheetStaff]:
    """Header fields for each staff, read from Staff Management."""
    if not people:
        return []
    profiles = {
        row.id: row
        for row in (await db.scalars(select(StaffProfile).where(StaffProfile.id.in_([p.id for p in people])))).all()
    }
    grade_ids = {p.audit_grade_id for p in profiles.values() if p.audit_grade_id}
    approver_ids = {p.default_approver_id for p in profiles.values() if p.default_approver_id}
    grades = {
        row.id: row.label
        for row in (await db.scalars(select(JobListItem).where(JobListItem.id.in_(grade_ids)))).all()
    } if grade_ids else {}
    approvers = {
        row.id: row.full_name
        for row in (await db.scalars(select(Unit).where(Unit.id.in_(approver_ids)))).all()
    } if approver_ids else {}
    out = []
    for person in people:
        profile = profiles.get(person.id)
        grade_id = profile.audit_grade_id if profile else None
        approver_id = profile.default_approver_id if profile else None
        out.append(MyTimesheetStaff(
            id=person.id,
            code=person.code,
            full_name=person.full_name,
            audit_grade_id=grade_id if grade_id in grades else None,
            audit_grade=grades.get(grade_id),
            default_approver_id=approver_id if approver_id in approvers else None,
            default_approver=approvers.get(approver_id),
        ))
    return out


async def _present_one(db: DB, entry_id: uuid.UUID) -> TimesheetEntryOut:
    entry = (await svc.load_entries(db, TimesheetEntry.id == entry_id))[0]
    same_day = await svc.load_entries(
        db, TimesheetEntry.staff_unit_id == entry.staff_unit_id, TimesheetEntry.work_date == entry.work_date
    )
    rows = svc.present(same_day, date.today())
    return next(row for row in rows if row.id == entry_id)


@router.get("/access", response_model=TimesheetAccessOut)
async def timesheet_access(user: CurrentUser, db: DB) -> TimesheetAccessOut:
    """Whose Daily Timesheet the login may open, and whether it sees team reports."""
    people = await _team_staff(db, user)
    own = await db.get(Unit, user.staff_unit_id) if user.staff_unit_id else None
    if people is None:
        people = [own] if own else []
    elif own is not None and own.id not in {p.id for p in people}:
        people = [own, *people]
    return TimesheetAccessOut(
        own_staff_id=own.id if own else None,
        can_view_team=(await _team_scope(db, user))[0],
        can_review_team=_is_admin(user),
        staff=await _staff_headers(db, people),
    )


@router.get("/mine", response_model=MyTimesheetOut)
async def my_timesheet(
    user: CurrentUser,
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
    return MyTimesheetOut(
        staff=(await _staff_headers(db, [staff]))[0],
        standard_day_hours=float(svc.STANDARD_DAY_HOURS),
        entries=svc.present(entries, date.today()),
    )


@router.post("/mine", response_model=TimesheetEntryOut, status_code=status.HTTP_201_CREATED)
async def add_my_entry(
    body: TimesheetEntryInput, user: CurrentUser, db: DB, staff_unit_id: uuid.UUID | None = None
) -> TimesheetEntryOut:
    staff = await _target_staff(db, user, staff_unit_id)
    values = await svc.validate_entry(db, user, body)
    profile = await db.get(StaffProfile, staff.id)
    entry = TimesheetEntry(
        staff_unit_id=staff.id,
        audit_grade_id=profile.audit_grade_id if profile else None,
        entered_by_user_id=user.id,
        **values,
    )
    db.add(entry)
    await db.commit()
    return await _present_one(db, entry.id)


@router.patch("/mine/{entry_id}", response_model=TimesheetEntryOut)
async def update_my_entry(
    entry_id: uuid.UUID,
    body: TimesheetEntryInput,
    user: CurrentUser,
    db: DB,
    staff_unit_id: uuid.UUID | None = None,
) -> TimesheetEntryOut:
    staff = await _target_staff(db, user, staff_unit_id)
    entry = await _staff_entry(db, staff, entry_id)
    if entry.status not in svc.EDITABLE_STATUSES:
        raise HTTPException(status_code=409, detail="Submitted or approved lines cannot be changed.")
    values = await svc.validate_entry(db, user, body)
    for field, value in values.items():
        setattr(entry, field, value)
    profile = await db.get(StaffProfile, staff.id)
    entry.audit_grade_id = profile.audit_grade_id if profile else None
    await db.commit()
    return await _present_one(db, entry.id)


@router.delete("/mine/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_my_entry(
    entry_id: uuid.UUID, user: CurrentUser, db: DB, staff_unit_id: uuid.UUID | None = None
) -> Response:
    staff = await _target_staff(db, user, staff_unit_id)
    entry = await _staff_entry(db, staff, entry_id)
    if entry.status not in svc.EDITABLE_STATUSES:
        raise HTTPException(status_code=409, detail="Submitted or approved lines cannot be deleted.")
    await db.delete(entry)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/mine/submit", response_model=list[TimesheetEntryOut])
async def submit_my_entries(
    body: TimesheetSubmit, user: CurrentUser, db: DB, staff_unit_id: uuid.UUID | None = None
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
    now = datetime.now(timezone.utc)
    for entry in entries:
        entry.status = "submitted"
        entry.submitted_at = now
        entry.approver_unit_id = await svc.pick_approver(db, entry, staff.id)
        entry.reviewed_at = None
        entry.reviewed_by_user_id = None
        entry.review_note = None
    await db.commit()
    ids = [entry.id for entry in entries]
    refreshed = await svc.load_entries(db, TimesheetEntry.id.in_(ids))
    return svc.present(refreshed, date.today())


@router.get("/review", response_model=list[TimesheetEntryOut])
async def review_queue(
    user: CurrentUser,
    db: DB,
    scope: Literal["mine", "all"] = "mine",
    entry_status: TimesheetStatusFilter = Query(default="submitted", alias="status"),
    date_from: date | None = None,
    date_to: date | None = None,
    staff_unit_id: uuid.UUID | None = None,
) -> list[TimesheetEntryOut]:
    """mine = lines waiting for this login as approver; all = the team report."""
    clauses = []
    if scope == "mine":
        if user.staff_unit_id is None:
            raise HTTPException(status_code=409, detail=NOT_LINKED)
        clauses.append(TimesheetEntry.approver_unit_id == user.staff_unit_id)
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
    entries = await svc.load_entries(db, *clauses, limit=REVIEW_LIMIT)
    return svc.present(entries, date.today(), await svc.daily_normal_hours(db, entries))


async def _reviewable(db: DB, user: User, ids: list[uuid.UUID]) -> list[TimesheetEntry]:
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
        is_approver = user.staff_unit_id is not None and entry.approver_unit_id == user.staff_unit_id
        if not is_approver and entry.id not in allowed_by_team:
            raise HTTPException(status_code=403, detail="You are not the approver for some of these lines.")
        if entry.status != "submitted":
            raise HTTPException(status_code=409, detail="Only submitted lines can be approved or queried.")
    return entries


async def _finish_review(
    db: DB, user: User, body: TimesheetReviewAction, new_status: str, note: str | None
) -> list[TimesheetEntryOut]:
    entries = await _reviewable(db, user, body.ids)
    now = datetime.now(timezone.utc)
    for entry in entries:
        entry.status = new_status
        entry.reviewed_by_user_id = user.id
        entry.reviewed_at = now
        entry.review_note = note
    await db.commit()
    refreshed = await svc.load_entries(db, TimesheetEntry.id.in_(body.ids))
    return svc.present(refreshed, date.today(), await svc.daily_normal_hours(db, refreshed))


@router.post("/review/approve", response_model=list[TimesheetEntryOut])
async def approve_entries(body: TimesheetReviewAction, user: CurrentUser, db: DB) -> list[TimesheetEntryOut]:
    return await _finish_review(db, user, body, "approved", (body.note or "").strip() or None)


@router.post("/review/query", response_model=list[TimesheetEntryOut])
async def query_entries(body: TimesheetReviewAction, user: CurrentUser, db: DB) -> list[TimesheetEntryOut]:
    note = (body.note or "").strip()
    if not note:
        raise HTTPException(status_code=422, detail="Say what needs to change.")
    return await _finish_review(db, user, body, "queried", note)


@router.patch("/review/{entry_id}/hr", response_model=TimesheetEntryOut)
async def set_hr_status(entry_id: uuid.UUID, body: TimesheetHrStatus, user: AdminOnly, db: DB) -> TimesheetEntryOut:
    entries = await svc.load_entries(db, TimesheetEntry.id == entry_id)
    if not entries:
        raise HTTPException(status_code=404, detail="Timesheet line not found")
    staff = await db.get(Unit, entries[0].staff_unit_id)
    await require_team(db, user, staff.registered_location_id if staff else None)
    if body.hr_status_id is not None:
        item = await db.get(JobListItem, body.hr_status_id)
        if item is None or item.list_key != "hr_status":
            raise HTTPException(status_code=422, detail="Pick an HR status from Lists.")
    entries[0].hr_status_id = body.hr_status_id
    await db.commit()
    return await _present_one(db, entry_id)


@router.get("/dashboard", response_model=TimesheetDashboardOut)
async def dashboard(
    user: CurrentUser,
    db: DB,
    date_from: date = Query(...),
    date_to: date = Query(...),
    location_id: uuid.UUID | None = None,
    staff_unit_id: uuid.UUID | None = None,
    job_id: uuid.UUID | None = None,
    include_drafts: bool = False,
) -> TimesheetDashboardOut:
    """Admins and managers see staff in their teams; everyone else sees only their own lines."""
    if date_to < date_from:
        raise HTTPException(status_code=422, detail="The end date is before the start date.")
    if (date_to - date_from).days > DASHBOARD_MAX_DAYS:
        raise HTTPException(status_code=422, detail=f"Pick at most {DASHBOARD_MAX_DAYS} days.")
    clauses = [TimesheetEntry.work_date >= date_from, TimesheetEntry.work_date <= date_to]
    allowed, limit = await _team_scope(db, user)
    if allowed:
        if limit is not None:
            clauses.append(limit)
        if location_id is not None and _is_admin(user):
            await require_team(db, user, location_id)
            clauses.append(
                TimesheetEntry.staff_unit_id.in_(select(Unit.id).where(Unit.registered_location_id == location_id))
            )
        if staff_unit_id is not None:
            clauses.append(TimesheetEntry.staff_unit_id == staff_unit_id)
    else:
        staff = await _my_staff(db, user)
        clauses.append(TimesheetEntry.staff_unit_id == staff.id)
    if job_id is not None:
        clauses.append(TimesheetEntry.job_id == job_id)
    if not include_drafts:
        clauses.append(TimesheetEntry.status != "draft")
    entries = await svc.load_entries(db, *clauses)
    return await svc.build_dashboard(db, entries, date_from, date_to, include_drafts)
