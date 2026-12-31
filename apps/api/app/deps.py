import uuid
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth_cookies import ACCESS_COOKIE, STAFF_SHIFT_COOKIE
from app.config import settings
from app.database import get_db
from app.models.staff_profile import StaffProfile
from app.models.unit import Unit, UnitStatus
from app.models.user import Role, User
from app.services.auth import decode_token
from app.services.team_access import mark_staff_portal

bearer_scheme = HTTPBearer(auto_error=False)

DB = Annotated[AsyncSession, Depends(get_db)]


async def get_current_user(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    db: DB,
) -> User:
    token = credentials.credentials if credentials else None
    if not token:
        token = request.cookies.get(ACCESS_COOKIE)
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token")
    try:
        payload = decode_token(token, expected_type="access")
    except jwt.PyJWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token")

    user = await db.execute(select(User).where(User.id == uuid.UUID(payload["sub"])))
    user = user.scalar_one_or_none()
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found or inactive")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_roles(*roles: Role):
    """Dependency factory that restricts access to specific roles."""
    role_values = {r.value for r in roles}

    async def _check(user: CurrentUser) -> User:
        if user.role not in role_values:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")
        return user
    return _check


AdminOnly = Annotated[User, Depends(require_roles(Role.admin, Role.superadmin))]
OfficeOnly = Annotated[User, Depends(require_roles(Role.user, Role.admin, Role.superadmin))]
SuperAdminOnly = Annotated[User, Depends(require_roles(Role.superadmin))]


async def get_current_staff(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    db: DB,
) -> Unit:
    token = credentials.credentials if credentials else None
    if not token:
        token = request.cookies.get(STAFF_SHIFT_COOKIE)
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token")
    try:
        payload = decode_token(token, expected_type="staff_shift")
        unit_id = uuid.UUID(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token")

    unit = await db.get(Unit, unit_id)
    if (
        not unit
        or unit.unit_type != "staff"
        or not unit.is_active
        or unit.status != UnitStatus.active.value
    ):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Staff not found or inactive")
    return unit


CurrentStaff = Annotated[Unit, Depends(get_current_staff)]


async def get_timesheet_actor(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    db: DB,
) -> User:
    """A web login, or a PIN login acting as the linked account with own-timesheet access only.

    PIN logins must send a Bearer token, so a staff cookie left in the browser is
    never picked up by the office pages.
    """
    token = credentials.credentials if credentials else None
    try:
        is_staff = bool(token) and decode_token(token, expected_type="staff_shift") is not None
    except jwt.PyJWTError:
        is_staff = False
    if not is_staff:
        return await get_current_user(request, credentials, db)

    if settings.APP_BRAND != "cpa":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token")
    staff = await get_current_staff(request, credentials, db)
    profile = await db.get(StaffProfile, staff.id)
    if profile is None or not profile.shift_pin_hash:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Staff not found or inactive")
    # Office login can be off. A linked account is still enough for PIN timesheets.
    user = await db.scalar(select(User).where(User.staff_unit_id == staff.id))
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Timesheets are not set up for you yet. Ask an admin to link a login account to your staff record.",
        )
    # Detached so the downgrade below can never be written back.
    db.expunge(user)
    user.role = Role.user.value
    user.is_hr_reviewer = False
    user.hr_can_review_own = False
    mark_staff_portal(user, staff.registered_location_id)
    return user


TimesheetActor = Annotated[User, Depends(get_timesheet_actor)]


async def get_scanner_staff(staff: CurrentStaff, db: DB) -> Unit:
    """Staff unit allowed to take attendance (scan other units' QR) in the app."""
    from app.models.staff_profile import StaffProfile

    profile = await db.get(StaffProfile, staff.id)
    if not profile or not profile.can_take_attendance:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Attendance scanning not permitted",
        )
    return staff


ScannerStaff = Annotated[Unit, Depends(get_scanner_staff)]
