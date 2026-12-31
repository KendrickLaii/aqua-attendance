import uuid
from datetime import date

from fastapi import APIRouter, HTTPException, Query, Request, Response, status
from sqlalchemy import false, or_, select
from app.auth_cookies import clear_staff_shift_cookie, set_staff_shift_cookie
from app.config import settings
from app.deps import AdminOnly, CurrentStaff, DB
from app.limiter import hit_account_limit, limiter
from app.models.location import Location
from app.models.shift import Shift, ShiftTemplate
from app.models.shift_request import ShiftRequest, ShiftRequestStatus
from app.models.staff_profile import StaffProfile
from app.models.unit import Unit, UnitStatus, unit_scan_locations
from app.models.user import User
from app.schemas.shift import (
    ShiftOut,
    ShiftRequestCreate,
    ShiftRequestOut,
    ShiftRequestReject,
    ShiftTemplateOut,
    StaffClientOut,
    StaffLocationOut,
    StaffShiftLogin,
    StaffShiftLoginOut,
    StaffShiftMe,
    StaffShiftWeek,
    StaffTeamMember,
    StaffTeamWeek,
)
from app.services import audit_log as audit_log_svc
from app.services.auth import create_staff_shift_token, hash_password, verify_password
from app.services.staff_shifts import (
    assert_client_on_team,
    assert_request_slot,
    copy_request_to_shift,
    find_staff_for_login,
    mark_reviewed,
    search_team_clients,
    units_by_id,
    uses_employee_id,
)
from app.services.team_access import assigned_team_ids, require_team, team_filter

router = APIRouter(prefix="/staff-shifts", tags=["staff-shifts"])
admin_router = APIRouter(prefix="/shift-requests", tags=["shift-requests"])

MAX_RANGE_DAYS = 62


def _request_out(
    row: ShiftRequest,
    unit: Unit | None = None,
    client: Unit | None = None,
) -> ShiftRequestOut:
    data = ShiftRequestOut.model_validate(row)
    if unit is not None:
        data.unit_code = unit.code
        data.unit_name = unit.full_name
    if client is not None:
        data.client_code = client.code
        data.client_name = client.full_name
    return data


async def _request_out_loaded(db: DB, row: ShiftRequest, unit: Unit | None) -> ShiftRequestOut:
    client = await db.get(Unit, row.client_unit_id) if row.client_unit_id else None
    return _request_out(row, unit, client)


async def _load_request(db: DB, request_id: uuid.UUID) -> tuple[ShiftRequest, Unit]:
    result = await db.execute(
        select(ShiftRequest, Unit)
        .join(Unit, Unit.id == ShiftRequest.unit_id)
        .where(ShiftRequest.id == request_id)
    )
    row = result.one_or_none()
    if not row:
        raise HTTPException(status_code=404, detail="Shift request not found")
    return row


@router.post("/login", response_model=StaffShiftLoginOut)
@limiter.limit(settings.LOGIN_SHARED_RATE_LIMIT)
async def staff_login(request: Request, response: Response, body: StaffShiftLogin, db: DB) -> StaffShiftLoginOut:
    login_id = body.code.strip()
    hit_account_limit("staff-login", login_id, settings.LOGIN_RATE_LIMIT)
    unit = await find_staff_for_login(db, login_id)
    profile = await db.get(StaffProfile, unit.id) if unit else None
    if (
        not unit
        or not profile
        or not profile.shift_pin_hash
        or not verify_password(body.pin, profile.shift_pin_hash)
    ):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    if not unit.is_active or unit.status != UnitStatus.active.value:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Staff record is inactive")

    token = create_staff_shift_token(str(unit.id))
    set_staff_shift_cookie(response, token, request=request)
    return StaffShiftLoginOut(
        access_token=token,
        unit=await _staff_me(db, unit, profile),
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def staff_logout(request: Request, response: Response) -> None:
    clear_staff_shift_cookie(response, request=request)


@router.get("/me", response_model=StaffShiftMe)
async def staff_me(staff: CurrentStaff, db: DB) -> StaffShiftMe:
    return await _staff_me(db, staff, await db.get(StaffProfile, staff.id))


async def _staff_me(db: DB, staff: Unit, profile: StaffProfile | None) -> StaffShiftMe:
    linked = None
    if uses_employee_id() and settings.JOB_MANAGEMENT_ENABLED:
        linked = await db.scalar(select(User.id).where(User.staff_unit_id == staff.id))
    return StaffShiftMe(
        id=staff.id,
        code=staff.code,
        full_name=staff.full_name,
        can_take_attendance=bool(profile and profile.can_take_attendance),
        employee_id=profile.employee_id if profile else None,
        has_timesheet_access=linked is not None,
    )


@router.get("/templates", response_model=list[ShiftTemplateOut])
async def staff_templates(staff: CurrentStaff, db: DB) -> list[ShiftTemplate]:
    from app.services.staff_shifts import allowed_location_ids

    ids = await allowed_location_ids(db, staff)
    query = select(ShiftTemplate).order_by(ShiftTemplate.sort_order, ShiftTemplate.start_time, ShiftTemplate.name)
    team_templates = ShiftTemplate.location_id.in_(ids) if ids else false()
    query = query.where(or_(ShiftTemplate.location_id.is_(None), team_templates))
    result = await db.execute(query)
    return list(result.scalars().all())


@router.get("/locations", response_model=list[StaffLocationOut])
async def staff_locations(staff: CurrentStaff, db: DB) -> list[Location]:
    from app.services.staff_shifts import allowed_location_ids

    ids = await allowed_location_ids(db, staff)
    result = await db.execute(select(Location).where(Location.id.in_(ids)).order_by(Location.name_en))
    return list(result.scalars().all())


@router.get("/clients", response_model=list[StaffClientOut])
async def staff_clients(
    staff: CurrentStaff,
    db: DB,
    location_id: uuid.UUID,
    q: str = Query(default="", max_length=100),
) -> list[Unit]:
    from app.services.staff_shifts import allowed_location_ids

    if location_id not in await allowed_location_ids(db, staff):
        raise HTTPException(status_code=422, detail="location is not assigned to this staff member")
    return await search_team_clients(db, location_id=location_id, query=q)


@router.get("/week", response_model=StaffShiftWeek)
async def staff_week(
    staff: CurrentStaff,
    db: DB,
    start: date = Query(description="First day (inclusive)"),
    end: date = Query(description="Last day (inclusive)"),
) -> StaffShiftWeek:
    if end < start:
        raise HTTPException(status_code=422, detail="end must be on or after start")
    if (end - start).days >= MAX_RANGE_DAYS:
        raise HTTPException(status_code=422, detail=f"Date range cannot exceed {MAX_RANGE_DAYS} days")

    shift_rows = list(
        (
            await db.scalars(
                select(Shift)
                .where(Shift.unit_id == staff.id, Shift.shift_date >= start, Shift.shift_date <= end)
                .order_by(Shift.shift_date, Shift.start_time)
            )
        ).all()
    )
    request_rows = list(
        (
            await db.scalars(
                select(ShiftRequest)
                .where(
                    ShiftRequest.unit_id == staff.id,
                    ShiftRequest.shift_date >= start,
                    ShiftRequest.shift_date <= end,
                    ShiftRequest.status.in_([ShiftRequestStatus.pending.value, ShiftRequestStatus.rejected.value]),
                )
                .order_by(ShiftRequest.shift_date, ShiftRequest.start_time)
            )
        ).all()
    )
    clients = await units_by_id(
        db,
        {row.client_unit_id for row in (*shift_rows, *request_rows) if row.client_unit_id},
    )
    shift_out: list[ShiftOut] = []
    for row in shift_rows:
        item = ShiftOut.model_validate(row)
        client = clients.get(row.client_unit_id) if row.client_unit_id else None
        if client is not None:
            item.client_code = client.code
            item.client_name = client.full_name
        shift_out.append(item)
    return StaffShiftWeek(
        shifts=shift_out,
        requests=[
            _request_out(row, staff, clients.get(row.client_unit_id) if row.client_unit_id else None)
            for row in request_rows
        ],
    )


@router.get("/team-week", response_model=StaffTeamWeek)
async def staff_team_week(
    staff: CurrentStaff,
    db: DB,
    start: date = Query(description="First day (inclusive)"),
    end: date = Query(description="Last day (inclusive)"),
) -> StaffTeamWeek:
    """Confirmed shifts on this staff member's teams. No other teams, no requests."""
    if end < start:
        raise HTTPException(status_code=422, detail="end must be on or after start")
    if (end - start).days >= MAX_RANGE_DAYS:
        raise HTTPException(status_code=422, detail=f"Date range cannot exceed {MAX_RANGE_DAYS} days")

    from app.services.staff_shifts import allowed_location_ids

    ids = await allowed_location_ids(db, staff)
    if not ids:
        return StaffTeamWeek(staff=[], shifts=[])

    on_team = or_(
        Unit.registered_location_id.in_(ids),
        Unit.id.in_(
            select(unit_scan_locations.c.unit_id).where(unit_scan_locations.c.location_id.in_(ids))
        ),
    )
    roster = list(
        (
            await db.scalars(
                select(Unit).where(Unit.unit_type == "staff", on_team).order_by(Unit.code, Unit.full_name)
            )
        ).all()
    )
    shift_rows = list(
        (
            await db.scalars(
                select(Shift)
                .where(Shift.location_id.in_(ids), Shift.shift_date >= start, Shift.shift_date <= end)
                .order_by(Shift.shift_date, Shift.start_time)
            )
        ).all()
    )
    with_shifts = {row.unit_id for row in shift_rows}
    visible = [unit for unit in roster if unit.is_active or unit.id in with_shifts]
    missing = with_shifts - {unit.id for unit in visible}
    if missing:
        extra = list(
            (
                await db.scalars(
                    select(Unit).where(Unit.id.in_(missing), Unit.unit_type == "staff")
                )
            ).all()
        )
        visible.extend(extra)
        visible.sort(key=lambda unit: (unit.code, unit.full_name))
    clients = await units_by_id(db, {row.client_unit_id for row in shift_rows if row.client_unit_id})
    shift_out: list[ShiftOut] = []
    for row in shift_rows:
        item = ShiftOut.model_validate(row)
        client = clients.get(row.client_unit_id) if row.client_unit_id else None
        if client is not None:
            item.client_code = client.code
            item.client_name = client.full_name
        shift_out.append(item)
    return StaffTeamWeek(
        staff=[
            StaffTeamMember(id=unit.id, code=unit.code, full_name=unit.full_name, is_active=unit.is_active)
            for unit in visible
        ],
        shifts=shift_out,
    )


@router.post("/requests", response_model=ShiftRequestOut, status_code=status.HTTP_201_CREATED)
async def create_request(body: ShiftRequestCreate, staff: CurrentStaff, db: DB) -> ShiftRequestOut:
    await assert_request_slot(
        db,
        unit=staff,
        location_id=body.location_id,
        shift_date=body.shift_date,
        start_time=body.start_time,
        end_time=body.end_time,
        template_id=body.template_id,
    )
    client = None
    if body.client_unit_id is not None:
        client = await assert_client_on_team(
            db, client_unit_id=body.client_unit_id, location_id=body.location_id
        )
    row = ShiftRequest(unit_id=staff.id, status=ShiftRequestStatus.pending.value, **body.model_dump())
    db.add(row)
    await db.commit()
    await db.refresh(row)
    await audit_log_svc.log_audit(
        db,
        user_id=None,
        action="CREATE",
        table_name="shift_requests",
        record_id=row.id,
        new_values=body.model_dump(),
        description=f"Staff {staff.code} ({staff.full_name}) created shift request for {body.shift_date}",
    )
    return _request_out(row, staff, client)


@router.delete("/requests/{request_id}", response_model=ShiftRequestOut)
async def cancel_request(request_id: uuid.UUID, staff: CurrentStaff, db: DB) -> ShiftRequestOut:
    row, unit = await _load_request(db, request_id)
    if row.unit_id != staff.id:
        raise HTTPException(status_code=404, detail="Shift request not found")
    if row.status not in (ShiftRequestStatus.pending.value, ShiftRequestStatus.rejected.value):
        raise HTTPException(status_code=409, detail="Only a pending or rejected request can be removed")
    previous = row.status
    row.status = ShiftRequestStatus.cancelled.value
    await db.commit()
    await db.refresh(row)
    await audit_log_svc.log_audit(
        db,
        user_id=None,
        action="UPDATE",
        table_name="shift_requests",
        record_id=request_id,
        old_values={"status": previous},
        new_values={"status": row.status},
        description=f"Staff {staff.code} ({staff.full_name}) removed shift request {request_id}",
    )
    return await _request_out_loaded(db, row, unit)


@admin_router.get("", response_model=list[ShiftRequestOut])
async def list_shift_requests(
    _admin: AdminOnly,
    db: DB,
    status_filter: str | None = Query(default=ShiftRequestStatus.pending.value, alias="status"),
) -> list[ShiftRequestOut]:
    if status_filter and status_filter not in {s.value for s in ShiftRequestStatus}:
        raise HTTPException(status_code=422, detail="Unknown request status")
    q = (
        select(ShiftRequest, Unit)
        .join(Unit, Unit.id == ShiftRequest.unit_id)
        .order_by(ShiftRequest.shift_date, ShiftRequest.start_time)
    )
    if status_filter:
        q = q.where(ShiftRequest.status == status_filter)
    limited = team_filter(ShiftRequest.location_id, await assigned_team_ids(db, _admin))
    if limited is not None:
        q = q.where(limited)
    result = await db.execute(q)
    pairs = result.all()
    clients = await units_by_id(db, {row.client_unit_id for row, _unit in pairs if row.client_unit_id})
    return [
        _request_out(row, unit, clients.get(row.client_unit_id) if row.client_unit_id else None)
        for row, unit in pairs
    ]


@admin_router.post("/{request_id}/approve", response_model=ShiftRequestOut)
async def approve_shift_request(request_id: uuid.UUID, admin: AdminOnly, db: DB) -> ShiftRequestOut:
    row, unit = await _load_request(db, request_id)
    await require_team(db, admin, row.location_id)
    if row.status != ShiftRequestStatus.pending.value:
        raise HTTPException(status_code=409, detail="Only a pending request can be approved")
    try:
        await assert_request_slot(
            db,
            unit=unit,
            location_id=row.location_id,
            shift_date=row.shift_date,
            start_time=row.start_time,
            end_time=row.end_time,
            template_id=row.template_id,
            exclude_request_id=row.id,
        )
    except HTTPException as exc:
        if exc.status_code == 409:
            raise
        raise HTTPException(status_code=409, detail=exc.detail) from exc
    shift = copy_request_to_shift(row, admin_id=admin.id)
    db.add(shift)
    await db.flush()
    row.shift_id = shift.id
    mark_reviewed(row, admin_id=admin.id, status=ShiftRequestStatus.approved.value)
    await db.commit()
    await db.refresh(row)
    await audit_log_svc.log_audit(
        db,
        user_id=admin.id,
        action="UPDATE",
        table_name="shift_requests",
        record_id=request_id,
        old_values={"status": ShiftRequestStatus.pending.value},
        new_values={"status": row.status},
        description=f"Approved shift request {request_id}",
    )
    return await _request_out_loaded(db, row, unit)


@admin_router.post("/{request_id}/reject", response_model=ShiftRequestOut)
async def reject_shift_request(
    request_id: uuid.UUID, body: ShiftRequestReject, admin: AdminOnly, db: DB
) -> ShiftRequestOut:
    row, unit = await _load_request(db, request_id)
    await require_team(db, admin, row.location_id)
    if row.status != ShiftRequestStatus.pending.value:
        raise HTTPException(status_code=409, detail="Only a pending request can be rejected")
    reason = body.reason.strip() if body.reason else None
    mark_reviewed(row, admin_id=admin.id, status=ShiftRequestStatus.rejected.value, reason=reason or None)
    await db.commit()
    await db.refresh(row)
    await audit_log_svc.log_audit(
        db,
        user_id=admin.id,
        action="UPDATE",
        table_name="shift_requests",
        record_id=request_id,
        old_values={"status": ShiftRequestStatus.pending.value},
        new_values={"status": row.status, "reason": reason},
        description=f"Rejected shift request {request_id}" + (f": {reason}" if reason else ""),
    )
    return await _request_out_loaded(db, row, unit)
