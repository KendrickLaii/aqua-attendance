import uuid
from datetime import date, datetime, timezone
from typing import Literal

from fastapi import APIRouter, HTTPException, Query, Response, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.deps import DB, AdminOnly, CurrentUser
from app.models.job_list_item import JobListItem
from app.models.staff_profile import StaffProfile
from app.models.timesheet_entry import TimesheetEntry
from app.models.unit import Unit
from app.models.user import Role, User
from app.schemas.timesheet import (
    MyTimesheetOut,
    MyTimesheetProfile,
    MyTimesheetStaff,
    TimesheetDashboardOut,
    TimesheetEntryInput,
    TimesheetEntryOut,
    TimesheetHrStatus,
    TimesheetReviewAction,
    TimesheetStatus,
    TimesheetSubmit,
)
from app.services import timesheets as svc
from app.services.team_access import assigned_team_ids, require_team, team_filter
from app.services.job_lists import check_staff_job_fields

router = APIRouter(prefix="/timesheets", tags=["job-management"])

MAX_RANGE_DAYS = 93
REVIEW_LIMIT = 1000
DASHBOARD_MAX_DAYS = 366


async def _my_staff(db: DB, user: User) -> Unit:
    if user.staff_unit_id is None:
        raise HTTPException(status_code=409, detail="Ask an admin to link your login to your staff record first.")
    staff = await db.get(Unit, user.staff_unit_id)
    if staff is None:
        raise HTTPException(status_code=409, detail="Ask an admin to link your login to your staff record first.")
    return staff


def _check_range(date_from: date, date_to: date) -> None:
    if date_to < date_from:
        raise HTTPException(status_code=422, detail="The end date is before the start date.")
    if (date_to - date_from).days > MAX_RANGE_DAYS:
        raise HTTPException(status_code=422, detail=f"Pick at most {MAX_RANGE_DAYS} days.")


async def _my_entry(db: DB, staff: Unit, entry_id: uuid.UUID) -> TimesheetEntry:
    entries = await svc.load_entries(db, TimesheetEntry.id == entry_id)
    if not entries or entries[0].staff_unit_id != staff.id:
        raise HTTPException(status_code=404, detail="Timesheet line not found")
    return entries[0]


async def _staff_header(db: DB, staff: Unit) -> MyTimesheetStaff:
    profile = await db.get(StaffProfile, staff.id)
    grade = await db.get(JobListItem, profile.audit_grade_id) if profile and profile.audit_grade_id else None
    approver = await db.get(Unit, profile.default_approver_id) if profile and profile.default_approver_id else None
    return MyTimesheetStaff(
        id=staff.id,
        code=staff.code,
        full_name=staff.full_name,
        audit_grade_id=grade.id if grade else None,
        audit_grade=grade.label if grade else None,
        default_approver_id=approver.id if approver else None,
        default_approver=approver.full_name if approver else None,
    )


async def _present_one(db: DB, entry_id: uuid.UUID) -> TimesheetEntryOut:
    entry = (await svc.load_entries(db, TimesheetEntry.id == entry_id))[0]
    same_day = await svc.load_entries(
        db, TimesheetEntry.staff_unit_id == entry.staff_unit_id, TimesheetEntry.work_date == entry.work_date
    )
    rows = svc.present(same_day, date.today())
    return next(row for row in rows if row.id == entry_id)


@router.get("/mine", response_model=MyTimesheetOut)
async def my_timesheet(
    user: CurrentUser,
    db: DB,
    date_from: date = Query(...),
    date_to: date = Query(...),
) -> MyTimesheetOut:
    staff = await _my_staff(db, user)
    _check_range(date_from, date_to)
    entries = await svc.load_entries(
        db,
        TimesheetEntry.staff_unit_id == staff.id,
        TimesheetEntry.work_date >= date_from,
        TimesheetEntry.work_date <= date_to,
    )
    return MyTimesheetOut(
        staff=await _staff_header(db, staff),
        standard_day_hours=float(svc.STANDARD_DAY_HOURS),
        entries=svc.present(entries, date.today()),
    )


@router.patch("/mine/profile", response_model=MyTimesheetStaff)
async def update_my_profile(body: MyTimesheetProfile, user: CurrentUser, db: DB) -> MyTimesheetStaff:
    """The timesheet header. The person types it here, the same way the Excel sheet does."""
    staff = await _my_staff(db, user)
    name = body.full_name.strip()
    code = body.code.strip()
    if not name or not code:
        raise HTTPException(status_code=422, detail="Enter your name and staff ID.")
    taken = await db.scalar(select(Unit.id).where(func.lower(Unit.code) == code.lower(), Unit.id != staff.id))
    if taken is not None:
        raise HTTPException(status_code=409, detail="That staff ID is already used.")
    await check_staff_job_fields(db, staff.id, body.audit_grade_id, body.default_approver_id)
    staff.full_name = name
    staff.code = code
    profile = await db.get(StaffProfile, staff.id)
    if profile is None:
        profile = StaffProfile(id=staff.id)
        db.add(profile)
    profile.audit_grade_id = body.audit_grade_id
    profile.default_approver_id = body.default_approver_id
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status_code=409, detail="That staff ID is already used.")
    await db.refresh(staff)
    return await _staff_header(db, staff)


@router.post("/mine", response_model=TimesheetEntryOut, status_code=status.HTTP_201_CREATED)
async def add_my_entry(body: TimesheetEntryInput, user: CurrentUser, db: DB) -> TimesheetEntryOut:
    staff = await _my_staff(db, user)
    values = await svc.validate_entry(db, user, body)
    profile = await db.get(StaffProfile, staff.id)
    entry = TimesheetEntry(
        staff_unit_id=staff.id,
        audit_grade_id=profile.audit_grade_id if profile else None,
        **values,
    )
    db.add(entry)
    await db.commit()
    return await _present_one(db, entry.id)


@router.patch("/mine/{entry_id}", response_model=TimesheetEntryOut)
async def update_my_entry(
    entry_id: uuid.UUID, body: TimesheetEntryInput, user: CurrentUser, db: DB
) -> TimesheetEntryOut:
    staff = await _my_staff(db, user)
    entry = await _my_entry(db, staff, entry_id)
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
async def delete_my_entry(entry_id: uuid.UUID, user: CurrentUser, db: DB) -> Response:
    staff = await _my_staff(db, user)
    entry = await _my_entry(db, staff, entry_id)
    if entry.status not in svc.EDITABLE_STATUSES:
        raise HTTPException(status_code=409, detail="Submitted or approved lines cannot be deleted.")
    await db.delete(entry)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/mine/submit", response_model=list[TimesheetEntryOut])
async def submit_my_entries(body: TimesheetSubmit, user: CurrentUser, db: DB) -> list[TimesheetEntryOut]:
    """Submit every draft or queried line in the range."""
    staff = await _my_staff(db, user)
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


def _is_admin(user: User) -> bool:
    return user.role in (Role.admin.value, Role.superadmin.value)


async def _admin_scope(db: DB, user: User):
    """Admins review lines of staff registered in their teams; superadmin sees all."""
    teams = await assigned_team_ids(db, user)
    if teams is None:
        return None
    staff_in_teams = select(Unit.id).where(team_filter(Unit.registered_location_id, teams))
    return TimesheetEntry.staff_unit_id.in_(staff_in_teams)


@router.get("/review", response_model=list[TimesheetEntryOut])
async def review_queue(
    user: CurrentUser,
    db: DB,
    scope: Literal["mine", "all"] = "mine",
    entry_status: TimesheetStatus | None = Query(default="submitted", alias="status"),
    date_from: date | None = None,
    date_to: date | None = None,
    staff_unit_id: uuid.UUID | None = None,
) -> list[TimesheetEntryOut]:
    clauses = []
    if scope == "mine":
        if user.staff_unit_id is None:
            raise HTTPException(status_code=409, detail="Ask an admin to link your login to your staff record first.")
        clauses.append(TimesheetEntry.approver_unit_id == user.staff_unit_id)
    else:
        if not _is_admin(user):
            raise HTTPException(status_code=403, detail="Only admins can see every team's timesheets.")
        limit = await _admin_scope(db, user)
        if limit is not None:
            clauses.append(limit)
    if entry_status is not None:
        clauses.append(TimesheetEntry.status == entry_status)
    else:
        clauses.append(TimesheetEntry.status != "draft")
    if date_from is not None:
        clauses.append(TimesheetEntry.work_date >= date_from)
    if date_to is not None:
        clauses.append(TimesheetEntry.work_date <= date_to)
    if staff_unit_id is not None:
        clauses.append(TimesheetEntry.staff_unit_id == staff_unit_id)
    entries = await svc.load_entries(db, *clauses, limit=REVIEW_LIMIT)
    return svc.present(entries, date.today(), await svc.daily_normal_hours(db, entries))


async def _reviewable(db: DB, user: User, ids: list[uuid.UUID]) -> list[TimesheetEntry]:
    entries = await svc.load_entries(db, TimesheetEntry.id.in_(ids))
    if len(entries) != len(set(ids)):
        raise HTTPException(status_code=404, detail="Some timesheet lines were not found")
    admin_limit = await _admin_scope(db, user) if _is_admin(user) else None
    allowed_by_team: set[uuid.UUID] = set()
    if _is_admin(user):
        query = select(TimesheetEntry.id).where(TimesheetEntry.id.in_(ids))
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
    """Admins see staff in their teams; everyone else sees only their own lines."""
    if date_to < date_from:
        raise HTTPException(status_code=422, detail="The end date is before the start date.")
    if (date_to - date_from).days > DASHBOARD_MAX_DAYS:
        raise HTTPException(status_code=422, detail=f"Pick at most {DASHBOARD_MAX_DAYS} days.")
    clauses = [TimesheetEntry.work_date >= date_from, TimesheetEntry.work_date <= date_to]
    if _is_admin(user):
        limit = await _admin_scope(db, user)
        if limit is not None:
            clauses.append(limit)
        if location_id is not None:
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
