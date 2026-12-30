import uuid

from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy import func, select

from app.deps import DB, AdminOnly, TimesheetActor
from app.models.job_list_item import JobListItem
from app.models.staff_profile import StaffProfile
from app.schemas.job_list import JobListItemCreate, JobListItemOut, JobListItemUpdate, JobListKey
from app.services.job_lists import ensure_job_lists_seeded
from app.services.timesheets import list_item_in_use

router = APIRouter(prefix="/job-lists", tags=["job-management"])


async def _check_label(db: DB, list_key: str, label: str, exclude_id: uuid.UUID | None = None) -> None:
    query = select(JobListItem.id).where(
        JobListItem.list_key == list_key,
        func.lower(JobListItem.label) == label.lower(),
    )
    if exclude_id is not None:
        query = query.where(JobListItem.id != exclude_id)
    if await db.scalar(query) is not None:
        raise HTTPException(status_code=409, detail=f'"{label}" is already in this list.')


async def _check_code(db: DB, code: str, exclude_id: uuid.UUID | None = None) -> None:
    query = select(JobListItem.id).where(
        JobListItem.list_key == "activity",
        func.lower(JobListItem.code) == code.lower(),
    )
    if exclude_id is not None:
        query = query.where(JobListItem.id != exclude_id)
    if await db.scalar(query) is not None:
        raise HTTPException(status_code=409, detail=f'Code "{code}" is already used.')


async def _check_parent(db: DB, parent_id: uuid.UUID | None) -> None:
    if parent_id is None:
        raise HTTPException(status_code=422, detail="Pick the time category for this activity.")
    parent = await db.get(JobListItem, parent_id)
    if parent is None or parent.list_key != "category":
        raise HTTPException(status_code=422, detail="The parent must be a time category.")


def _clean_code(code: str | None) -> str | None:
    if code is None:
        return None
    return code.strip().upper() or None


@router.get("", response_model=list[JobListItemOut])
async def list_job_list_items(
    _actor: TimesheetActor,
    db: DB,
    list_key: JobListKey | None = None,
    include_inactive: bool = False,
) -> list[JobListItem]:
    await ensure_job_lists_seeded(db)
    query = select(JobListItem).order_by(JobListItem.list_key, JobListItem.sort_order, JobListItem.label)
    if list_key is not None:
        query = query.where(JobListItem.list_key == list_key)
    if not include_inactive:
        query = query.where(JobListItem.is_active.is_(True))
    result = await db.execute(query)
    return list(result.scalars().all())


@router.post("", response_model=JobListItemOut, status_code=status.HTTP_201_CREATED)
async def create_job_list_item(payload: JobListItemCreate, _actor: AdminOnly, db: DB) -> JobListItem:
    label = payload.label.strip()
    if not label:
        raise HTTPException(status_code=422, detail="Enter a name.")
    await _check_label(db, payload.list_key, label)

    code = None
    parent_id = None
    if payload.list_key == "activity":
        code = _clean_code(payload.code)
        if code is None:
            raise HTTPException(status_code=422, detail="Enter a code for the activity, e.g. NC-CPD.")
        await _check_code(db, code)
        await _check_parent(db, payload.parent_id)
        parent_id = payload.parent_id

    row = JobListItem(
        list_key=payload.list_key,
        label=label,
        code=code,
        parent_id=parent_id,
        is_chargeable=payload.is_chargeable if payload.list_key == "category" else False,
        can_supervise=payload.can_supervise if payload.list_key == "grade" else False,
        sort_order=payload.sort_order,
        is_active=payload.is_active,
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return row


@router.patch("/{item_id}", response_model=JobListItemOut)
async def update_job_list_item(
    item_id: uuid.UUID, payload: JobListItemUpdate, _actor: AdminOnly, db: DB
) -> JobListItem:
    row = await db.get(JobListItem, item_id)
    if row is None:
        raise HTTPException(status_code=404, detail="List item not found")
    data = payload.model_dump(exclude_unset=True)
    built_in = row.system_key is not None

    if "label" in data and data["label"] is not None:
        label = data["label"].strip()
        if not label:
            raise HTTPException(status_code=422, detail="Enter a name.")
        await _check_label(db, row.list_key, label, exclude_id=row.id)
        row.label = label

    if row.list_key == "activity":
        if "code" in data:
            code = _clean_code(data["code"])
            if code is None:
                raise HTTPException(status_code=422, detail="Enter a code for the activity, e.g. NC-CPD.")
            await _check_code(db, code, exclude_id=row.id)
            row.code = code
        if "parent_id" in data and data["parent_id"] != row.parent_id:
            if built_in:
                raise HTTPException(status_code=409, detail="Built-in activities stay in their time category.")
            await _check_parent(db, data["parent_id"])
            row.parent_id = data["parent_id"]

    if row.list_key == "category" and data.get("is_chargeable") is not None:
        if built_in and data["is_chargeable"] != row.is_chargeable:
            raise HTTPException(status_code=409, detail="Built-in categories keep their chargeable setting.")
        row.is_chargeable = data["is_chargeable"]

    if row.list_key == "grade" and data.get("can_supervise") is not None:
        row.can_supervise = data["can_supervise"]

    if data.get("is_active") is not None:
        if built_in and not data["is_active"]:
            raise HTTPException(status_code=409, detail="Built-in items cannot be turned off. Rename them instead.")
        row.is_active = data["is_active"]

    if data.get("sort_order") is not None:
        row.sort_order = data["sort_order"]

    await db.commit()
    await db.refresh(row)
    return row


@router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_job_list_item(item_id: uuid.UUID, _actor: AdminOnly, db: DB) -> Response:
    row = await db.get(JobListItem, item_id)
    if row is None:
        raise HTTPException(status_code=404, detail="List item not found")
    if row.system_key is not None:
        raise HTTPException(status_code=409, detail="Built-in items cannot be deleted. Rename them instead.")
    if row.list_key == "category":
        child = await db.scalar(select(JobListItem.id).where(JobListItem.parent_id == row.id).limit(1))
        if child is not None:
            raise HTTPException(status_code=409, detail="Move or delete the activities in this category first.")
    if row.list_key == "grade":
        in_use = await db.scalar(select(StaffProfile.id).where(StaffProfile.audit_grade_id == row.id).limit(1))
        if in_use is not None:
            raise HTTPException(status_code=409, detail="Some staff have this grade. Turn it off instead.")
    if await list_item_in_use(db, row.id):
        raise HTTPException(status_code=409, detail="Timesheets use this item. Turn it off instead.")
    await db.delete(row)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
