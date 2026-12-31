import uuid

from fastapi import APIRouter, HTTPException, Query, Request, Response, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import selectinload

from app.deps import DB, AdminOnly, OfficeOnly, TimesheetActor
from app.models.job import Job
from app.models.location import Location
from app.models.timesheet_entry import TimesheetEntry
from app.models.unit import Unit
from app.schemas.job import JobCreate, JobOut, JobStatus, JobUpdate
from app.services import audit_log as audit_svc
from app.services.team_access import assigned_team_ids, require_team, team_filter
from app.utils.search import ilike_contains

router = APIRouter(prefix="/jobs", tags=["job-management"])

_LOAD = (
    selectinload(Job.location),
    selectinload(Job.client),
    selectinload(Job.partner),
    selectinload(Job.eqr),
    selectinload(Job.manager),
)

_STAFF_FIELDS = {"partner_id": "Engagement partner", "eqr_id": "EQR", "manager_id": "Engagement manager"}


async def _load(db: DB, job_id: uuid.UUID) -> Job:
    job = await db.scalar(select(Job).options(*_LOAD).where(Job.id == job_id))
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    return job


async def _check_refs(db: DB, data: dict) -> None:
    if data.get("location_id") is not None and await db.get(Location, data["location_id"]) is None:
        raise HTTPException(status_code=422, detail="Team not found")
    if "client_id" in data:
        client = await db.get(Unit, data["client_id"])
        if client is None or client.unit_type != "student":
            raise HTTPException(status_code=422, detail="Pick a client for this job")
    for field, label in _STAFF_FIELDS.items():
        if data.get(field) is None:
            continue
        person = await db.get(Unit, data[field])
        if person is None or person.unit_type != "staff":
            raise HTTPException(status_code=422, detail=f"{label} must be a staff member")


async def _check_code(db: DB, location_id: uuid.UUID, code: str, exclude_id: uuid.UUID | None = None) -> None:
    query = select(Job.id).where(Job.location_id == location_id, func.lower(Job.code) == code.lower())
    if exclude_id is not None:
        query = query.where(Job.id != exclude_id)
    if await db.scalar(query) is not None:
        raise HTTPException(status_code=409, detail=f'Job code "{code}" is already used in this team')


def _clean(data: dict) -> dict:
    for field in ("code", "engagement", "stock_code", "year_end", "notes"):
        if isinstance(data.get(field), str):
            data[field] = data[field].strip() or None
    for field in ("code", "engagement"):
        if field in data and data[field] is None:
            raise HTTPException(status_code=422, detail=f"{field.capitalize()} is required")
    return data


@router.get("", response_model=list[JobOut])
async def list_jobs(
    actor: TimesheetActor,
    db: DB,
    response: Response,
    location_id: uuid.UUID | None = None,
    client_id: uuid.UUID | None = None,
    entity_category: str | None = None,
    job_status: JobStatus | None = Query(default=None, alias="status"),
    search: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=500),
) -> list[Job]:
    clauses = []
    scope = team_filter(Job.location_id, await assigned_team_ids(db, actor))
    if scope is not None:
        clauses.append(scope)
    if location_id is not None:
        clauses.append(Job.location_id == location_id)
    if client_id is not None:
        clauses.append(Job.client_id == client_id)
    if entity_category is not None:
        if entity_category not in {"pie", "non_pie"}:
            raise HTTPException(status_code=422, detail="entity_category must be pie or non_pie")
        clauses.append(Job.entity_category == entity_category)
    if job_status is not None:
        clauses.append(Job.status == job_status)
    if search and search.strip():
        clients = select(Unit.id).where(
            or_(ilike_contains(Unit.full_name, search), ilike_contains(Unit.code, search))
        )
        clauses.append(
            or_(
                ilike_contains(Job.code, search),
                ilike_contains(Job.engagement, search),
                Job.client_id.in_(clients),
            )
        )

    total = await db.scalar(select(func.count()).select_from(Job).where(*clauses)) or 0
    response.headers["X-Total-Count"] = str(total)
    result = await db.execute(
        select(Job)
        .options(*_LOAD)
        .where(*clauses)
        .order_by(Job.status, Job.code)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    return list(result.scalars().all())


@router.get("/{job_id}", response_model=JobOut)
async def get_job(job_id: uuid.UUID, actor: OfficeOnly, db: DB) -> Job:
    job = await _load(db, job_id)
    await require_team(db, actor, job.location_id)
    return job


@router.post("", response_model=JobOut, status_code=status.HTTP_201_CREATED)
async def create_job(body: JobCreate, actor: AdminOnly, db: DB, request: Request) -> Job:
    data = _clean(body.model_dump())
    await require_team(db, actor, body.location_id)
    await _check_refs(db, data)
    await _check_code(db, body.location_id, data["code"])

    job = Job(**data)
    db.add(job)
    await db.commit()
    await audit_svc.log_audit(
        db,
        user_id=actor.id,
        action="CREATE",
        table_name="jobs",
        record_id=job.id,
        new_values=body.model_dump(mode="json"),
        description=f"Created job {job.code}",
        request=request,
    )
    return await _load(db, job.id)


@router.patch("/{job_id}", response_model=JobOut)
async def update_job(job_id: uuid.UUID, body: JobUpdate, actor: AdminOnly, db: DB, request: Request) -> Job:
    job = await _load(db, job_id)
    await require_team(db, actor, job.location_id)
    data = _clean(body.model_dump(exclude_unset=True))
    for field in ("location_id", "client_id", "entity_category", "status"):
        if field in data and data[field] is None:
            data.pop(field)
    if "location_id" in data:
        await require_team(db, actor, data["location_id"])
    await _check_refs(db, data)
    if "code" in data or "location_id" in data:
        await _check_code(db, data.get("location_id", job.location_id), data.get("code", job.code), job.id)

    old_values = {field: getattr(job, field) for field in data}
    for field, value in data.items():
        setattr(job, field, value)
    await db.commit()
    await audit_svc.log_audit(
        db,
        user_id=actor.id,
        action="UPDATE",
        table_name="jobs",
        record_id=job.id,
        old_values=old_values,
        new_values=data,
        description=f"Updated job {job.code}",
        request=request,
    )
    return await _load(db, job.id)


@router.delete("/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_job(job_id: uuid.UUID, actor: AdminOnly, db: DB, request: Request) -> Response:
    job = await _load(db, job_id)
    await require_team(db, actor, job.location_id)
    if await db.scalar(select(TimesheetEntry.id).where(TimesheetEntry.job_id == job_id).limit(1)):
        raise HTTPException(status_code=409, detail="Staff have logged time on this job. Set it to Closed instead.")
    code = job.code
    await db.delete(job)
    await db.commit()
    await audit_svc.log_audit(
        db,
        user_id=actor.id,
        action="DELETE",
        table_name="jobs",
        record_id=job_id,
        description=f"Deleted job {code}",
        request=request,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
