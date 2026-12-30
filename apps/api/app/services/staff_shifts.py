"""Staff shift portal: PIN login and self-service shift requests."""

import uuid
from datetime import date, datetime, time, timezone

from fastapi import HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.location import Location
from app.models.shift import Shift, ShiftTemplate
from app.models.shift_request import ShiftRequest, ShiftRequestStatus
from app.models.staff_profile import StaffProfile
from app.models.unit import Unit, unit_scan_locations


def uses_employee_id() -> bool:
    """CPA-brand sites sign staff in with Employee ID; others keep the staff code."""
    return settings.APP_BRAND == "cpa"


async def find_staff_for_login(db: AsyncSession, login_id: str) -> Unit | None:
    key = login_id.strip().lower()
    if not key:
        return None
    if uses_employee_id():
        query = select(Unit).join(StaffProfile, StaffProfile.id == Unit.id).where(
            func.lower(func.trim(StaffProfile.employee_id)) == key
        )
    else:
        query = select(Unit).where(func.lower(Unit.code) == key)
    rows = (await db.scalars(query.where(Unit.unit_type == "staff").limit(2))).all()
    return rows[0] if len(rows) == 1 else None


async def check_employee_id(db: AsyncSession, staff_id: uuid.UUID, data: dict) -> None:
    """Employee ID is a login name on CPA sites, so it must be unique ignoring case."""
    if not uses_employee_id() or "employee_id" not in data:
        return
    value = (data["employee_id"] or "").strip() or None
    data["employee_id"] = value
    if value is None:
        return
    taken = await db.scalar(select(StaffProfile.id).where(
        func.lower(func.trim(StaffProfile.employee_id)) == value.lower(), StaffProfile.id != staff_id
    ).limit(1))
    if taken is not None:
        raise HTTPException(status_code=409, detail=f'Employee ID "{value}" is already used.')


def times_overlap(start_a: time, end_a: time, start_b: time, end_b: time) -> bool:
    return start_a < end_b and start_b < end_a


async def allowed_location_ids(db: AsyncSession, unit: Unit) -> set[uuid.UUID]:
    result = await db.execute(
        select(unit_scan_locations.c.location_id).where(unit_scan_locations.c.unit_id == unit.id)
    )
    ids = set(result.scalars().all())
    ids.add(unit.registered_location_id)
    return ids


async def assert_request_slot(
    db: AsyncSession,
    *,
    unit: Unit,
    location_id: uuid.UUID,
    shift_date: date,
    start_time: time,
    end_time: time,
    template_id: uuid.UUID | None,
    exclude_request_id: uuid.UUID | None = None,
) -> None:
    if location_id not in await allowed_location_ids(db, unit):
        raise HTTPException(status_code=422, detail="location is not assigned to this staff member")
    if not await db.scalar(select(Location.id).where(Location.id == location_id)):
        raise HTTPException(status_code=422, detail="location_id does not reference an existing location")
    if template_id and not await db.scalar(select(ShiftTemplate.id).where(ShiftTemplate.id == template_id)):
        raise HTTPException(status_code=422, detail="template_id does not reference an existing shift template")

    shifts = await db.scalars(select(Shift).where(Shift.unit_id == unit.id, Shift.shift_date == shift_date))
    pending = await db.scalars(
        select(ShiftRequest).where(
            ShiftRequest.unit_id == unit.id,
            ShiftRequest.shift_date == shift_date,
            ShiftRequest.status == ShiftRequestStatus.pending.value,
        )
    )
    for row in (*shifts.all(), *pending.all()):
        if exclude_request_id is not None and getattr(row, "id", None) == exclude_request_id:
            continue
        if times_overlap(start_time, end_time, row.start_time, row.end_time):
            raise HTTPException(
                status_code=409,
                detail="This shift overlaps an existing shift or pending request",
            )


def copy_request_to_shift(request: ShiftRequest, *, admin_id: uuid.UUID) -> Shift:
    return Shift(
        unit_id=request.unit_id,
        location_id=request.location_id,
        shift_date=request.shift_date,
        start_time=request.start_time,
        end_time=request.end_time,
        title=request.title,
        color=request.color,
        notes=request.notes,
        template_id=request.template_id,
        client_unit_id=request.client_unit_id,
        created_by_id=admin_id,
        updated_by_id=admin_id,
    )


async def assert_client_on_team(
    db: AsyncSession,
    *,
    client_unit_id: uuid.UUID,
    location_id: uuid.UUID,
) -> Unit:
    """The client must already exist, be active, and be registered at this team."""
    client = await db.get(Unit, client_unit_id)
    if (
        client is None
        or client.unit_type != "student"
        or not client.is_active
        or client.registered_location_id != location_id
    ):
        raise HTTPException(status_code=422, detail="Choose a client registered at this team")
    return client


async def search_team_clients(
    db: AsyncSession,
    *,
    location_id: uuid.UUID,
    query: str,
    limit: int = 40,
) -> list[Unit]:
    stmt = (
        select(Unit)
        .where(
            Unit.unit_type == "student",
            Unit.is_active.is_(True),
            Unit.registered_location_id == location_id,
        )
        .order_by(Unit.code)
        .limit(limit)
    )
    needle = query.strip().lower()
    if needle:
        like = f"%{needle}%"
        stmt = stmt.where(
            or_(func.lower(Unit.code).like(like), func.lower(Unit.full_name).like(like))
        )
    result = await db.scalars(stmt)
    return list(result.all())


async def units_by_id(db: AsyncSession, unit_ids: set[uuid.UUID]) -> dict[uuid.UUID, Unit]:
    if not unit_ids:
        return {}
    rows = await db.scalars(select(Unit).where(Unit.id.in_(unit_ids)))
    return {unit.id: unit for unit in rows.all()}


def mark_reviewed(request: ShiftRequest, *, admin_id: uuid.UUID, status: str, reason: str | None = None) -> None:
    request.status = status
    request.reviewed_by_id = admin_id
    request.reviewed_at = datetime.now(timezone.utc)
    request.reject_reason = reason
