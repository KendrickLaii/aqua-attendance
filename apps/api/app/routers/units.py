import uuid

from fastapi import APIRouter, HTTPException, Query, Request, Response, UploadFile, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import selectinload

from app.deps import DB, OfficeOnly
from app.models.user import Role, User
from app.services.team_access import assigned_team_ids, require_team, team_filter
from app.models.attendance import AttendanceEvent
from app.models.course_enrollment import CourseEnrollment
from app.models.job import Job
from app.models.timesheet_entry import TimesheetEntry
from app.models.payroll_record import PayrollRecord
from app.models.tuition_invoice import TuitionInvoice
from app.models.unit import Unit, unit_scan_locations
from app.models.staff_profile import StaffProfile
from app.models.student_profile import StudentProfile
from app.config import settings
from app.schemas.client_import import ClientImportIssue, ClientImportResult
from app.schemas.unit import UnitCreate, UnitOut, UnitUpdate
from app.services import client_import as client_import_svc
from app.services import unit as unit_svc
from app.services.job_lists import check_staff_job_fields, take_approvers
from app.services.staff_shifts import check_employee_id
from app.services import audit_log as audit_svc
from app.utils.search import ilike_contains

router = APIRouter(prefix="/units", tags=["units"])

_PAY_FIELDS = (
    "salary_grade",
    "pay_type",
    "hourly_rate",
    "monthly_salary",
    "ot_multiplier",
    "commission_rate",
)


def _present(unit: Unit, viewer) -> UnitOut:
    out = UnitOut.from_unit(unit)
    if viewer.role == Role.user.value and out.staff_profile is not None:
        for field in _PAY_FIELDS:
            setattr(out.staff_profile, field, None)
    return out


def _reject_staff_write(viewer, unit_type: str) -> None:
    if viewer.role == Role.user.value and unit_type == "staff":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Staff records are managed by a store manager")

_VALID_ATTENDANCE_STATUSES = frozenset({"checked_in", "checked_out"})
_VALID_EMPLOYMENT_TYPES = frozenset({"part_time", "full_time"})

_UNIT_LOAD_OPTIONS = (
    selectinload(Unit.registered_location),
    selectinload(Unit.scan_locations),
    selectinload(Unit.student_profile),
    selectinload(Unit.staff_profile),
)


def _unit_filters(
    *,
    unit_type: str | None,
    is_active: bool | None,
    search: str | None,
    attendance_status: str | None,
    employment_type: str | None,
    registered_location_id: uuid.UUID | None,
    scan_location_id: uuid.UUID | None,
) -> list:
    clauses = []
    if unit_type:
        clauses.append(Unit.unit_type == unit_type)
    if is_active is not None:
        clauses.append(Unit.is_active == is_active)
    if search:
        clauses.append(
            or_(
                ilike_contains(Unit.code, search),
                ilike_contains(Unit.full_name, search),
                ilike_contains(Unit.english_name, search),
                Unit.id.in_(
                    select(StaffProfile.id).where(ilike_contains(StaffProfile.employee_id, search))
                ),
            )
        )
    if attendance_status:
        clauses.append(Unit.attendance_status == attendance_status)
    if registered_location_id is not None:
        clauses.append(Unit.registered_location_id == registered_location_id)
    if scan_location_id is not None:
        clauses.append(
            Unit.id.in_(
                select(unit_scan_locations.c.unit_id).where(
                    unit_scan_locations.c.location_id == scan_location_id
                )
            )
        )
    if employment_type:
        clauses.append(StaffProfile.employment_type == employment_type)
    return clauses


@router.get("", response_model=list[UnitOut])
async def list_units(
    _admin: OfficeOnly,
    db: DB,
    response: Response,
    unit_type: str | None = None,
    is_active: bool | None = None,
    search: str | None = None,
    attendance_status: str | None = None,
    employment_type: str | None = None,
    registered_location_id: uuid.UUID | None = None,
    scan_location_id: uuid.UUID | None = None,
    audit_grade_id: uuid.UUID | None = None,
    entity_category: str | None = None,
    staff_status: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
) -> list[UnitOut]:
    if attendance_status and attendance_status not in _VALID_ATTENDANCE_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="attendance_status must be checked_in or checked_out",
        )
    if employment_type and employment_type not in _VALID_EMPLOYMENT_TYPES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="employment_type must be part_time or full_time",
        )
    if entity_category and entity_category not in {"pie", "non_pie"}:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="entity_category must be pie or non_pie",
        )
    if staff_status and staff_status not in {
        "missing_employee_id",
        "pin_not_set",
        "no_login",
        "office_login_off",
    }:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="staff_status must be missing_employee_id, pin_not_set, no_login or office_login_off",
        )

    clauses = _unit_filters(
        unit_type=unit_type,
        is_active=is_active,
        search=search,
        attendance_status=attendance_status,
        employment_type=employment_type,
        registered_location_id=registered_location_id,
        scan_location_id=scan_location_id,
    )
    if audit_grade_id is not None:
        clauses.append(Unit.id.in_(select(StaffProfile.id).where(StaffProfile.audit_grade_id == audit_grade_id)))
    if entity_category is not None:
        clauses.append(
            Unit.id.in_(select(StudentProfile.id).where(StudentProfile.entity_category == entity_category))
        )
    if staff_status == "missing_employee_id":
        clauses.append(
            Unit.id.in_(
                select(StaffProfile.id).where(
                    or_(StaffProfile.employee_id.is_(None), StaffProfile.employee_id == "")
                )
            )
        )
    elif staff_status == "pin_not_set":
        clauses.append(Unit.id.in_(select(StaffProfile.id).where(StaffProfile.shift_pin_hash.is_(None))))
    elif staff_status == "no_login":
        clauses.append(
            Unit.id.notin_(select(User.staff_unit_id).where(User.staff_unit_id.is_not(None)))
        )
    elif staff_status == "office_login_off":
        clauses.append(
            Unit.id.in_(
                select(User.staff_unit_id).where(
                    User.staff_unit_id.is_not(None),
                    User.is_active.is_(False),
                )
            )
        )
    if scan_location_id is not None:
        await require_team(db, _admin, scan_location_id)
    else:
        limited = team_filter(Unit.registered_location_id, await assigned_team_ids(db, _admin))
        if limited is not None:
            clauses.append(limited)

    count_q = select(func.count()).select_from(Unit)
    q = select(Unit).options(*_UNIT_LOAD_OPTIONS)
    if employment_type:
        count_q = count_q.join(StaffProfile, StaffProfile.id == Unit.id)
        q = q.join(StaffProfile, StaffProfile.id == Unit.id)
    if clauses:
        count_q = count_q.where(*clauses)
        q = q.where(*clauses)
    total = await db.scalar(count_q) or 0

    q = q.order_by(Unit.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(q)
    response.headers["X-Total-Count"] = str(total)
    return [_present(unit, _admin) for unit in result.scalars().all()]


@router.post("", response_model=UnitOut, status_code=status.HTTP_201_CREATED)
async def create_unit(
    body: UnitCreate, admin: OfficeOnly, db: DB, request: Request
) -> UnitOut:
    _reject_staff_write(admin, body.unit_type)
    await require_team(db, admin, body.registered_location_id)
    for scan_location_id in body.scan_location_ids:
        await require_team(db, admin, scan_location_id)
    existing = await db.execute(select(Unit).where(Unit.code == body.code))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Unit code already exists")

    _registered, scan_locs = await unit_svc.resolve_unit_locations(
        db,
        registered_location_id=body.registered_location_id,
        scan_location_ids=body.scan_location_ids,
    )

    unit_data = body.model_dump(
        exclude={"scan_location_ids", "student_profile", "staff_profile"}
    )
    unit = Unit(**unit_data)
    unit.scan_locations = scan_locs
    db.add(unit)
    await db.flush()

    # Create corresponding profile in the same transaction
    if unit.unit_type == "student" and body.student_profile:
        db.add(StudentProfile(id=unit.id, **body.student_profile.model_dump()))
    elif unit.unit_type == "staff" and body.staff_profile:
        await check_staff_job_fields(db, unit.id, body.staff_profile.audit_grade_id, None)
        profile_data = body.staff_profile.model_dump()
        await check_employee_id(db, unit.id, profile_data)
        approvers = await take_approvers(db, unit.id, profile_data)
        profile = StaffProfile(id=unit.id, **profile_data)
        profile.set_approvers(approvers or [])
        db.add(profile)

    await db.commit()

    # Audit log — fire-and-forget; separate DB call so it doesn't affect main tx
    await audit_svc.log_audit(
        db,
        user_id=admin.id,
        action="CREATE",
        table_name="units",
        record_id=unit.id,
        new_values=unit_data,
        description=f"Created {unit.unit_type} unit {unit.code}",
        request=request,
    )

    loaded = await unit_svc.load_unit_with_locations(db, unit.id)
    assert loaded is not None
    return _present(loaded, admin)


_CLIENT_IMPORT_MAX_BYTES = 10 * 1024 * 1024


def _client_import_result(plan: client_import_svc.ImportPlan, *, committed: bool) -> ClientImportResult:
    issues = [issue for row in plan.rows for issue in row.issues]
    return ClientImportResult(
        registered_location_id=plan.registered.id,
        scan_location_ids=[location.id for location in plan.scan_locations],
        created=plan.created,
        updated=plan.updated,
        skipped=plan.skipped,
        warnings=sum(1 for issue in issues if issue.level == "warning"),
        errors=sum(1 for issue in issues if issue.level == "error"),
        issues=[ClientImportIssue.model_validate(issue, from_attributes=True) for issue in issues],
        committed=committed,
    )


async def _read_client_import(file: UploadFile, admin, db: DB, *, commit: bool) -> ClientImportResult:
    if settings.APP_BRAND != "cpa":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    payload = await file.read()
    if len(payload) > _CLIENT_IMPORT_MAX_BYTES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="The file is larger than 10 MB",
        )
    plan = await client_import_svc.build_import_plan(db, payload)
    await require_team(db, admin, plan.registered.id)
    for location in plan.scan_locations:
        await require_team(db, admin, location.id)
    if commit:
        await client_import_svc.apply_import_plan(db, plan)
        await db.commit()
        await audit_svc.log_audit(
            db,
            user_id=admin.id,
            action="CREATE",
            table_name="units",
            description=f"Imported clients: created {plan.created}, updated {plan.updated}",
            batch_operation=True,
            new_values={"created": plan.created, "updated": plan.updated, "skipped": plan.skipped},
        )
    return _client_import_result(plan, committed=commit)


@router.post("/client-import/preview", response_model=ClientImportResult)
async def preview_client_import(file: UploadFile, admin: OfficeOnly, db: DB) -> ClientImportResult:
    return await _read_client_import(file, admin, db, commit=False)


@router.post("/client-import", response_model=ClientImportResult)
async def commit_client_import(file: UploadFile, admin: OfficeOnly, db: DB) -> ClientImportResult:
    return await _read_client_import(file, admin, db, commit=True)


@router.get("/{unit_id}", response_model=UnitOut)
async def get_unit(unit_id: uuid.UUID, _admin: OfficeOnly, db: DB) -> UnitOut:
    unit = await unit_svc.load_unit_with_locations(db, unit_id)
    if not unit:
        raise HTTPException(status_code=404, detail="Unit not found")
    await require_team(db, _admin, unit.registered_location_id)
    return _present(unit, _admin)


@router.patch("/{unit_id}", response_model=UnitOut)
async def update_unit(unit_id: uuid.UUID, body: UnitUpdate, _admin: OfficeOnly, db: DB) -> UnitOut:
    result = await db.execute(
        select(Unit)
        .options(*_UNIT_LOAD_OPTIONS)
        .where(Unit.id == unit_id)
    )
    unit = result.scalar_one_or_none()
    if not unit:
        raise HTTPException(status_code=404, detail="Unit not found")
    _reject_staff_write(_admin, unit.unit_type)
    await require_team(db, _admin, unit.registered_location_id)

    update_data = body.model_dump(exclude_unset=True)
    scan_ids = update_data.pop("scan_location_ids", None)
    registered_location_id = update_data.pop("registered_location_id", None)
    if registered_location_id is not None:
        await require_team(db, _admin, registered_location_id)
    if scan_ids is not None:
        for scan_location_id in scan_ids:
            await require_team(db, _admin, scan_location_id)

    if "code" in update_data:
        dup = await db.execute(
            select(Unit).where(Unit.code == update_data["code"], Unit.id != unit_id)
        )
        if dup.scalar_one_or_none():
            raise HTTPException(status_code=409, detail="Unit code already exists")

    if registered_location_id is not None or scan_ids is not None:
        resolved_registered_id = (
            registered_location_id if registered_location_id is not None else unit.registered_location_id
        )
        resolved_scan_ids = (
            scan_ids
            if scan_ids is not None
            else [loc.id for loc in unit.scan_locations]
        )
        _registered, scan_locs = await unit_svc.resolve_unit_locations(
            db,
            registered_location_id=resolved_registered_id,
            scan_location_ids=resolved_scan_ids,
        )
        unit.registered_location_id = resolved_registered_id
        await unit_svc.replace_scan_locations(unit, scan_locs)

    old_values = {field: getattr(unit, field) for field in update_data}
    for field, value in update_data.items():
        setattr(unit, field, value)
    await db.commit()

    await audit_svc.log_audit(
        db,
        user_id=_admin.id,
        action="UPDATE",
        table_name="units",
        record_id=unit.id,
        old_values=old_values,
        new_values=update_data,
        description=f"Updated unit {unit.code}",
    )

    loaded = await unit_svc.load_unit_with_locations(db, unit_id)
    assert loaded is not None
    return _present(loaded, _admin)


@router.delete("/{unit_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_unit(unit_id: uuid.UUID, _admin: OfficeOnly, db: DB) -> None:
    result = await db.execute(select(Unit).where(Unit.id == unit_id))
    unit = result.scalar_one_or_none()
    if not unit:
        raise HTTPException(status_code=404, detail="Unit not found")
    _reject_staff_write(_admin, unit.unit_type)
    await require_team(db, _admin, unit.registered_location_id)

    has_events = await db.execute(
        select(AttendanceEvent.id).where(AttendanceEvent.unit_id == unit_id).limit(1)
    )
    if has_events.scalar_one_or_none():
        raise HTTPException(
            status_code=409,
            detail="Unit has attendance records. Set it inactive instead of deleting.",
        )

    has_enrollments = await db.execute(
        select(CourseEnrollment.id).where(CourseEnrollment.unit_id == unit_id).limit(1)
    )
    if has_enrollments.scalar_one_or_none():
        raise HTTPException(
            status_code=409,
            detail="Unit has course enrollments. Set it inactive instead of deleting.",
        )

    has_invoices = await db.execute(
        select(TuitionInvoice.id).where(TuitionInvoice.unit_id == unit_id).limit(1)
    )
    if has_invoices.scalar_one_or_none():
        raise HTTPException(
            status_code=409,
            detail="Unit has tuition invoices. Set it inactive instead of deleting.",
        )

    has_payroll = await db.execute(
        select(PayrollRecord.id).where(PayrollRecord.unit_id == unit_id).limit(1)
    )
    if has_payroll.scalar_one_or_none():
        raise HTTPException(
            status_code=409,
            detail="Unit has payroll records. Set it inactive instead of deleting.",
        )

    if await db.scalar(select(TimesheetEntry.id).where(TimesheetEntry.staff_unit_id == unit_id).limit(1)):
        raise HTTPException(
            status_code=409,
            detail="This staff member has timesheets in Job Management. Set it inactive instead of deleting.",
        )
    if await db.scalar(select(Job.id).where(Job.client_id == unit_id).limit(1)):
        raise HTTPException(
            status_code=409,
            detail="This client has jobs in Job Management. Set it inactive instead of deleting.",
        )

    await db.delete(unit)
    await db.commit()

    await audit_svc.log_audit(
        db,
        user_id=_admin.id,
        action="DELETE",
        table_name="units",
        record_id=unit_id,
        description=f"Deleted {unit.unit_type} unit {unit.code}",
    )
