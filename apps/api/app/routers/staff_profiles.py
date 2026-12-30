import secrets
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.deps import DB, AdminOnly
from app.models.unit import Unit
from app.services.team_access import require_team
from app.models.staff_profile import StaffProfile
from app.schemas.staff_profile import StaffProfileCreate, StaffProfileOut, StaffProfileUpdate, ShiftPinResetOut
from app.services import audit_log as audit_log_svc
from app.services.auth import hash_password
from app.services.job_lists import check_staff_job_fields, take_approvers
from app.services.staff_shifts import check_employee_id, uses_employee_id

router = APIRouter(prefix="/staff-profiles", tags=["staff-profiles"])


@router.get("/{unit_id}", response_model=StaffProfileOut)
async def get_staff_profile(unit_id: uuid.UUID, _admin: AdminOnly, db: DB) -> StaffProfileOut:
    result = await db.execute(
        select(StaffProfile)
        .options(selectinload(StaffProfile.unit))
        .where(StaffProfile.id == unit_id)
    )
    profile = result.scalar_one_or_none()
    if not profile:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Staff profile not found")
    await require_team(db, _admin, profile.unit.registered_location_id if profile.unit else None)
    return StaffProfileOut.model_validate(profile)


@router.post("/{unit_id}", response_model=StaffProfileOut, status_code=status.HTTP_201_CREATED)
async def create_staff_profile(
    unit_id: uuid.UUID, body: StaffProfileCreate, _admin: AdminOnly, db: DB
) -> StaffProfileOut:
    result = await db.execute(select(Unit).where(Unit.id == unit_id))
    unit = result.scalar_one_or_none()
    if not unit:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Unit not found")
    if unit.unit_type != "staff":
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Unit must be of type 'staff'",
        )
    await require_team(db, _admin, unit.registered_location_id)

    existing = await db.execute(select(StaffProfile).where(StaffProfile.id == unit_id))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Staff profile already exists")
    await check_staff_job_fields(db, unit_id, body.audit_grade_id, None)
    profile_data = body.model_dump()
    await check_employee_id(db, unit_id, profile_data)
    approvers = await take_approvers(db, unit_id, profile_data)

    profile = StaffProfile(id=unit_id, **profile_data)
    profile.set_approvers(approvers or [])
    db.add(profile)
    await db.commit()
    await db.refresh(profile)
    await audit_log_svc.log_audit(
        db,
        user_id=_admin.id,
        action="CREATE",
        table_name="staff_profiles",
        record_id=unit_id,
        new_values=body.model_dump(),
        description=f"Created staff profile for unit {unit_id}",
    )
    return StaffProfileOut.model_validate(profile)


@router.patch("/{unit_id}", response_model=StaffProfileOut)
async def update_staff_profile(
    unit_id: uuid.UUID, body: StaffProfileUpdate, _admin: AdminOnly, db: DB
) -> StaffProfileOut:
    result = await db.execute(select(StaffProfile).where(StaffProfile.id == unit_id))
    profile = result.scalar_one_or_none()
    if not profile:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Staff profile not found")
    unit = await db.get(Unit, unit_id)
    await require_team(db, _admin, unit.registered_location_id if unit else None)

    update_data = body.model_dump(exclude_unset=True)
    if update_data.get("can_take_attendance") is None:
        update_data.pop("can_take_attendance", None)
    if update_data.get("requires_timesheet") is None:
        update_data.pop("requires_timesheet", None)
    await check_staff_job_fields(db, unit_id, update_data.get("audit_grade_id"), None)
    await check_employee_id(db, unit_id, update_data)
    previous_approvers = profile.approver_ids
    approvers = await take_approvers(db, unit_id, update_data, previous_approvers)
    old_values = {field: getattr(profile, field) for field in update_data}
    for field, value in update_data.items():
        setattr(profile, field, value)
    if approvers is not None:
        profile.set_approvers(approvers)
        old_values["approver_ids"] = previous_approvers
        update_data["approver_ids"] = approvers
    await db.commit()
    await db.refresh(profile)
    await audit_log_svc.log_audit(
        db,
        user_id=_admin.id,
        action="UPDATE",
        table_name="staff_profiles",
        record_id=unit_id,
        old_values=old_values,
        new_values=update_data,
        description=f"Updated staff profile for unit {unit_id}",
    )
    return StaffProfileOut.model_validate(profile)


@router.post("/{unit_id}/shift-pin", response_model=ShiftPinResetOut)
async def reset_shift_pin(unit_id: uuid.UUID, _admin: AdminOnly, db: DB) -> ShiftPinResetOut:
    result = await db.execute(select(Unit).where(Unit.id == unit_id))
    unit = result.scalar_one_or_none()
    if not unit:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Unit not found")
    if unit.unit_type != "staff":
        raise HTTPException(status_code=422, detail="Unit must be of type 'staff'")
    await require_team(db, _admin, unit.registered_location_id)

    profile = await db.get(StaffProfile, unit_id)
    if uses_employee_id() and not (profile and (profile.employee_id or "").strip()):
        raise HTTPException(status_code=422, detail="Save an Employee ID before generating a PIN.")
    if not profile:
        profile = StaffProfile(id=unit_id)
        db.add(profile)

    pin = f"{secrets.randbelow(1_000_000):06d}"
    profile.shift_pin_hash = hash_password(pin)
    profile.shift_pin_set_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(profile)
    await audit_log_svc.log_audit(
        db,
        user_id=_admin.id,
        action="UPDATE",
        table_name="staff_profiles",
        record_id=unit_id,
        description=f"Reset shift PIN for staff {unit.code}",
    )
    return ShiftPinResetOut(pin=pin, shift_pin_set_at=profile.shift_pin_set_at)


@router.delete("/{unit_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_staff_profile(unit_id: uuid.UUID, _admin: AdminOnly, db: DB) -> None:
    result = await db.execute(select(StaffProfile).where(StaffProfile.id == unit_id))
    profile = result.scalar_one_or_none()
    if not profile:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Staff profile not found")
    unit = await db.get(Unit, unit_id)
    await require_team(db, _admin, unit.registered_location_id if unit else None)
    await db.delete(profile)
    await db.commit()
    await audit_log_svc.log_audit(
        db,
        user_id=_admin.id,
        action="DELETE",
        table_name="staff_profiles",
        record_id=unit_id,
        description=f"Deleted staff profile for unit {unit_id}",
    )
