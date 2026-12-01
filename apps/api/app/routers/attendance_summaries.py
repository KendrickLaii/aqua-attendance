import uuid
from datetime import date

from fastapi import APIRouter, HTTPException, Query, Response, status
from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import selectinload

from app.deps import DB, OfficeOnly
from app.services.team_access import assigned_team_ids, require_team, team_filter
from app.models.attendance_summary import AttendanceSummary
from app.models.unit import Unit
from app.schemas.attendance_summary import (
    AttendanceSummaryCreate,
    AttendanceSummaryOut,
    AttendanceSummaryOverviewOut,
    AttendanceSummaryOverviewStatsOut,
)
from app.services import audit_log as audit_log_svc
from app.services.generate_lock import acquire_generate_lock
from app.services.summary_generator import generate_monthly_summaries
from app.utils.search import ilike_contains

router = APIRouter(prefix="/attendance-summaries", tags=["attendance-summaries"])


def _summary_to_out(summary: AttendanceSummary) -> AttendanceSummaryOut:
    out = AttendanceSummaryOut.model_validate(summary)
    if summary.unit:
        out.unit_name = summary.unit.full_name
        out.unit_code = summary.unit.code
    return out


@router.get("", response_model=list[AttendanceSummaryOut])
async def list_attendance_summaries(
    _admin: OfficeOnly,
    db: DB,
    response: Response,
    unit_id: uuid.UUID | None = None,
    summary_date: date | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    unit_type: str | None = None,
    is_complete: bool | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
) -> list[AttendanceSummaryOut]:
    q = select(AttendanceSummary).options(selectinload(AttendanceSummary.unit))
    count_q = select(func.count()).select_from(AttendanceSummary)

    clauses = []
    limited = team_filter(Unit.registered_location_id, await assigned_team_ids(db, _admin))
    if limited is not None:
        clauses.append(AttendanceSummary.unit_id.in_(select(Unit.id).where(limited)))
    if unit_id:
        clauses.append(AttendanceSummary.unit_id == unit_id)
    if summary_date:
        clauses.append(AttendanceSummary.summary_date == summary_date)
    if date_from:
        clauses.append(AttendanceSummary.summary_date >= date_from)
    if date_to:
        clauses.append(AttendanceSummary.summary_date <= date_to)
    if is_complete is not None:
        clauses.append(AttendanceSummary.is_complete.is_(is_complete))

    if unit_type:
        q = q.join(AttendanceSummary.unit).where(Unit.unit_type == unit_type)
        count_q = count_q.join(AttendanceSummary.unit).where(Unit.unit_type == unit_type)

    if clauses:
        q = q.where(*clauses)
        count_q = count_q.where(*clauses)

    total = (await db.execute(count_q)).scalar_one()
    q = (
        q.order_by(AttendanceSummary.unit_id.asc(), AttendanceSummary.summary_date.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    result = await db.execute(q)
    response.headers["X-Total-Count"] = str(total)
    return [_summary_to_out(s) for s in result.scalars().all()]


@router.get("/overview", response_model=list[AttendanceSummaryOverviewOut])
async def list_attendance_summary_overview(
    _admin: OfficeOnly,
    db: DB,
    response: Response,
    date_from: date,
    date_to: date,
    unit_type: str | None = None,
    search: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
) -> list[AttendanceSummaryOverviewOut]:
    clauses = [
        AttendanceSummary.summary_date >= date_from,
        AttendanceSummary.summary_date <= date_to,
    ]
    limited = team_filter(Unit.registered_location_id, await assigned_team_ids(db, _admin))
    if limited is not None:
        clauses.append(limited)

    q = (
        select(
            Unit.id.label("unit_id"),
            Unit.full_name.label("unit_name"),
            Unit.code.label("unit_code"),
            Unit.unit_type.label("unit_type"),
            func.count(AttendanceSummary.id).label("days_present"),
            func.sum(
                case((AttendanceSummary.is_complete.is_(True), 1), else_=0)
            ).label("days_complete"),
            func.sum(
                case((AttendanceSummary.is_complete.is_(False), 1), else_=0)
            ).label("days_incomplete"),
            func.coalesce(func.sum(AttendanceSummary.regular_hours), 0).label(
                "total_regular_hours"
            ),
            func.coalesce(func.sum(AttendanceSummary.overtime_hours), 0).label(
                "total_overtime_hours"
            ),
            func.coalesce(func.sum(AttendanceSummary.regular_slots), 0).label(
                "total_regular_slots"
            ),
            func.coalesce(func.sum(AttendanceSummary.ot_slots), 0).label(
                "total_ot_slots"
            ),
            func.min(AttendanceSummary.summary_date).label("first_date"),
            func.max(AttendanceSummary.summary_date).label("last_date"),
        )
        .select_from(AttendanceSummary)
        .join(AttendanceSummary.unit)
    )
    count_q = (
        select(func.count(func.distinct(AttendanceSummary.unit_id)))
        .select_from(AttendanceSummary)
        .join(AttendanceSummary.unit)
    )

    if unit_type:
        clauses.append(Unit.unit_type == unit_type)
    if search:
        clauses.append(
            or_(
                ilike_contains(Unit.code, search),
                ilike_contains(Unit.full_name, search),
                ilike_contains(Unit.english_name, search),
            )
        )

    q = (
        q.where(*clauses)
        .group_by(Unit.id, Unit.full_name, Unit.code, Unit.unit_type)
        .order_by(Unit.code.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    count_q = count_q.where(*clauses)

    total = (await db.execute(count_q)).scalar_one()
    result = await db.execute(q)
    response.headers["X-Total-Count"] = str(total)

    return [
        AttendanceSummaryOverviewOut(
            unit_id=row.unit_id,
            unit_name=row.unit_name,
            unit_code=row.unit_code,
            unit_type=row.unit_type,
            days_present=row.days_present,
            days_complete=row.days_complete or 0,
            days_incomplete=row.days_incomplete or 0,
            total_regular_hours=float(row.total_regular_hours or 0),
            total_overtime_hours=float(row.total_overtime_hours or 0),
            total_regular_slots=int(row.total_regular_slots or 0),
            total_ot_slots=int(row.total_ot_slots or 0),
            first_date=row.first_date,
            last_date=row.last_date,
        )
        for row in result.all()
    ]


@router.get("/overview/stats", response_model=AttendanceSummaryOverviewStatsOut)
async def attendance_summary_overview_stats(
    _admin: OfficeOnly,
    db: DB,
    date_from: date,
    date_to: date,
    unit_type: str | None = None,
    search: str | None = None,
) -> AttendanceSummaryOverviewStatsOut:
    """Month-wide overview totals matching overview filters (not paginated)."""
    clauses = [
        AttendanceSummary.summary_date >= date_from,
        AttendanceSummary.summary_date <= date_to,
    ]
    limited = team_filter(Unit.registered_location_id, await assigned_team_ids(db, _admin))
    if limited is not None:
        clauses.append(limited)
    if unit_type:
        clauses.append(Unit.unit_type == unit_type)
    if search:
        clauses.append(
            or_(
                ilike_contains(Unit.code, search),
                ilike_contains(Unit.full_name, search),
                ilike_contains(Unit.english_name, search),
            )
        )

    q = (
        select(
            func.count(func.distinct(AttendanceSummary.unit_id)).label("people"),
            func.count(AttendanceSummary.id).label("days_present"),
            func.coalesce(
                func.sum(case((AttendanceSummary.is_complete.is_(True), 1), else_=0)),
                0,
            ).label("days_complete"),
            func.coalesce(
                func.sum(case((AttendanceSummary.is_complete.is_(False), 1), else_=0)),
                0,
            ).label("days_incomplete"),
            func.coalesce(func.sum(AttendanceSummary.regular_hours), 0).label(
                "total_regular_hours"
            ),
            func.coalesce(func.sum(AttendanceSummary.overtime_hours), 0).label(
                "total_overtime_hours"
            ),
            func.coalesce(func.sum(AttendanceSummary.regular_slots), 0).label(
                "total_regular_slots"
            ),
            func.coalesce(func.sum(AttendanceSummary.ot_slots), 0).label(
                "total_ot_slots"
            ),
        )
        .select_from(AttendanceSummary)
        .join(AttendanceSummary.unit)
        .where(*clauses)
    )
    row = (await db.execute(q)).one()
    return AttendanceSummaryOverviewStatsOut(
        people=int(row.people or 0),
        days_present=int(row.days_present or 0),
        days_complete=int(row.days_complete or 0),
        days_incomplete=int(row.days_incomplete or 0),
        total_regular_hours=float(row.total_regular_hours or 0),
        total_overtime_hours=float(row.total_overtime_hours or 0),
        total_regular_slots=int(row.total_regular_slots or 0),
        total_ot_slots=int(row.total_ot_slots or 0),
    )


@router.post("", response_model=AttendanceSummaryOut, status_code=status.HTTP_201_CREATED)
async def create_attendance_summary(
    _body: AttendanceSummaryCreate, _admin: OfficeOnly, _db: DB
) -> AttendanceSummaryOut:
    raise HTTPException(
        status_code=status.HTTP_405_METHOD_NOT_ALLOWED,
        detail="Manual attendance summaries are disabled. Use generate instead.",
    )


@router.get("/{summary_id}", response_model=AttendanceSummaryOut)
async def get_attendance_summary(
    summary_id: uuid.UUID, _admin: OfficeOnly, db: DB
) -> AttendanceSummaryOut:
    result = await db.execute(
        select(AttendanceSummary)
        .options(selectinload(AttendanceSummary.unit))
        .where(AttendanceSummary.id == summary_id)
    )
    summary = result.scalar_one_or_none()
    if not summary:
        raise HTTPException(status_code=404, detail="Attendance summary not found")
    await require_team(db, _admin, summary.unit.registered_location_id if summary.unit else None)
    return _summary_to_out(summary)


@router.post("/generate", status_code=status.HTTP_200_OK)
async def generate_summaries(
    admin: OfficeOnly,
    db: DB,
    year: int,
    month: int,
) -> dict:
    """Manually generate attendance summaries for a month.

    Admin selects year/month → system calculates daily summaries
    for every unit from attendance_events and inserts/updates rows.
    """
    if not (1 <= month <= 12):
        raise HTTPException(status_code=422, detail="month must be 1-12")

    team_ids = await assigned_team_ids(db, admin)
    await acquire_generate_lock(db, "summaries")
    result = await generate_monthly_summaries(db, year=year, month=month, team_ids=team_ids)

    await audit_log_svc.log_audit(
        db,
        user_id=admin.id,
        action="DATA_EXPORT",
        table_name="attendance_summaries",
        description=f"Generated summaries for {year}-{month:02d}: {result['created']} created, {result['updated']} updated",
    )

    return result
