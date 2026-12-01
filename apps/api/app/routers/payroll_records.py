import calendar
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, HTTPException, Query, Response, status
from sqlalchemy import case, func, select
from sqlalchemy.orm import selectinload

from app.deps import AdminOnly, DB
from app.models.payroll_record import PayrollRecord, PayrollStatus
from app.models.unit import Unit
from app.schemas.payroll_record import (
    PayrollRecordCreate,
    PayrollRecordOut,
    PayrollRecordStatsOut,
    PayrollRecordUpdate,
)
from app.services import audit_log as audit_log_svc
from app.services.payroll_generator import (
    collect_commission_rows,
    commission_base,
    commission_base_by_currency,
    detect_stale_summary_units,
    generate_monthly_payroll,
)
from app.services.generate_lock import acquire_generate_lock
from app.services.payroll_status import can_transition_payroll_status
from app.services.team_access import assigned_team_ids, require_team, team_filter

router = APIRouter(prefix="/payroll-records", tags=["payroll-records"])


def _record_to_out(record: PayrollRecord) -> PayrollRecordOut:
    out = PayrollRecordOut.model_validate(record)
    if record.unit:
        out.unit_name = record.unit.full_name
        out.unit_code = record.unit.code
    return out


def _money(value: object) -> Decimal:
    return Decimal(str(value or 0)).quantize(Decimal("0.01"))


def _recompute_payroll_totals(record: PayrollRecord) -> None:
    gross = (
        _money(record.base_salary)
        + _money(record.overtime_pay)
        + _money(record.holiday_pay)
        + _money(record.commission_pay)
        + _money(record.adjustment_1)
    )
    net = gross + _money(record.adjustment_2)
    record.gross_pay = float(gross)
    record.net_pay = float(net)


@router.get("", response_model=list[PayrollRecordOut])
async def list_payroll_records(
    _admin: AdminOnly,
    db: DB,
    response: Response,
    unit_id: uuid.UUID | None = None,
    status: str | None = None,
    unit_type: str | None = None,
    year: int | None = None,
    month: int | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
) -> list[PayrollRecordOut]:
    q = select(PayrollRecord).options(selectinload(PayrollRecord.unit))
    count_q = select(func.count()).select_from(PayrollRecord)

    clauses = []
    limited = team_filter(Unit.registered_location_id, await assigned_team_ids(db, _admin))
    if limited is not None:
        clauses.append(PayrollRecord.unit_id.in_(select(Unit.id).where(limited)))
    if unit_id:
        clauses.append(PayrollRecord.unit_id == unit_id)
    if status:
        clauses.append(PayrollRecord.status == status)
    if year and month:
        if not (1 <= month <= 12):
            raise HTTPException(status_code=422, detail="month must be 1-12")
        first_day = date(year, month, 1)
        last_day = date(year, month, calendar.monthrange(year, month)[1])
        clauses.append(PayrollRecord.payroll_period_start >= first_day)
        clauses.append(PayrollRecord.payroll_period_start <= last_day)

    needs_unit_join = unit_type is not None
    if unit_type:
        clauses.append(Unit.unit_type == unit_type)

    if clauses:
        if needs_unit_join:
            q = q.join(PayrollRecord.unit)
            count_q = count_q.join(PayrollRecord.unit)
        q = q.where(*clauses)
        count_q = count_q.where(*clauses)

    total = (await db.execute(count_q)).scalar_one()
    q = (
        q.order_by(PayrollRecord.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    result = await db.execute(q)
    response.headers["X-Total-Count"] = str(total)
    return [_record_to_out(r) for r in result.scalars().all()]


@router.get("/stats", response_model=PayrollRecordStatsOut)
async def payroll_record_stats(
    _admin: AdminOnly,
    db: DB,
    unit_id: uuid.UUID | None = None,
    status: str | None = None,
    unit_type: str | None = None,
    year: int | None = None,
    month: int | None = None,
) -> PayrollRecordStatsOut:
    """Month-wide payroll totals matching list filters (not paginated)."""
    clauses = []
    limited = team_filter(Unit.registered_location_id, await assigned_team_ids(db, _admin))
    if limited is not None:
        clauses.append(PayrollRecord.unit_id.in_(select(Unit.id).where(limited)))
    if unit_id:
        clauses.append(PayrollRecord.unit_id == unit_id)
    if status:
        clauses.append(PayrollRecord.status == status)
    if year and month:
        if not (1 <= month <= 12):
            raise HTTPException(status_code=422, detail="month must be 1-12")
        first_day = date(year, month, 1)
        last_day = date(year, month, calendar.monthrange(year, month)[1])
        clauses.append(PayrollRecord.payroll_period_start >= first_day)
        clauses.append(PayrollRecord.payroll_period_start <= last_day)

    q = select(
        func.count(PayrollRecord.id).label("records"),
        func.coalesce(func.sum(PayrollRecord.gross_pay), 0).label("total_gross_pay"),
        func.coalesce(func.sum(PayrollRecord.net_pay), 0).label("total_net_pay"),
        func.coalesce(
            func.sum(case((PayrollRecord.status == PayrollStatus.approved.value, 1), else_=0)),
            0,
        ).label("approved"),
        func.coalesce(
            func.sum(case((PayrollRecord.status == PayrollStatus.paid.value, 1), else_=0)),
            0,
        ).label("paid"),
        func.coalesce(
            func.sum(
                case(
                    (
                        PayrollRecord.status.in_(
                            [PayrollStatus.draft.value, PayrollStatus.calculated.value]
                        ),
                        1,
                    ),
                    else_=0,
                )
            ),
            0,
        ).label("pending"),
    ).select_from(PayrollRecord)

    if unit_type:
        q = q.join(PayrollRecord.unit).where(Unit.unit_type == unit_type)
    if clauses:
        q = q.where(*clauses)

    row = (await db.execute(q)).one()
    return PayrollRecordStatsOut(
        records=int(row.records or 0),
        total_gross_pay=float(row.total_gross_pay or 0),
        total_net_pay=float(row.total_net_pay or 0),
        approved=int(row.approved or 0),
        paid=int(row.paid or 0),
        pending=int(row.pending or 0),
    )


@router.post("", response_model=PayrollRecordOut, status_code=status.HTTP_201_CREATED)
async def create_payroll_record(
    body: PayrollRecordCreate, _admin: AdminOnly, db: DB
) -> PayrollRecordOut:
    if body.status != PayrollStatus.draft.value:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Payroll records must be created as draft",
        )
    record = PayrollRecord(**body.model_dump())
    db.add(record)
    await db.commit()
    await db.refresh(record)
    await audit_log_svc.log_audit(
        db,
        user_id=_admin.id,
        action="CREATE",
        table_name="payroll_records",
        record_id=record.id,
        new_values=body.model_dump(),
        description=f"Created payroll record {record.id}",
    )
    result = await db.execute(
        select(PayrollRecord)
        .options(selectinload(PayrollRecord.unit))
        .where(PayrollRecord.id == record.id)
    )
    return _record_to_out(result.scalar_one())


@router.get("/{record_id}", response_model=PayrollRecordOut)
async def get_payroll_record(
    record_id: uuid.UUID, _admin: AdminOnly, db: DB
) -> PayrollRecordOut:
    result = await db.execute(
        select(PayrollRecord)
        .options(selectinload(PayrollRecord.unit))
        .where(PayrollRecord.id == record_id)
    )
    record = result.scalar_one_or_none()
    if not record:
        raise HTTPException(status_code=404, detail="Payroll record not found")
    if record.unit is not None:
        await require_team(db, _admin, record.unit.registered_location_id)
    return _record_to_out(record)


@router.get("/{record_id}/commission-detail")
async def payroll_commission_detail(
    record_id: uuid.UUID, _admin: AdminOnly, db: DB
) -> dict:
    """Invoice breakdown behind a payroll record's commission adjustment."""
    record = await db.get(PayrollRecord, record_id)
    if not record:
        raise HTTPException(status_code=404, detail="Payroll record not found")
    unit = await db.get(Unit, record.unit_id)
    if unit is not None:
        await require_team(db, _admin, unit.registered_location_id)

    rows_by_unit, commission_staff, _ = await collect_commission_rows(
        db,
        record.payroll_period_start,
        record.payroll_period_end,
        unit_type="staff",
    )
    rows = rows_by_unit.get(
        record.unit_id, {"paid": [], "credit_notes": [], "awaiting": []}
    )

    staff = commission_staff.get(record.unit_id)
    if record.commission_rate_snapshot is not None:
        rate = float(record.commission_rate_snapshot)
    elif staff is not None and staff.commission_rate is not None:
        rate = float(staff.commission_rate)
    else:
        rate = None

    base_total, _ = commission_base(rows)
    amount = (
        float((base_total * Decimal(str(rate)) / 100).quantize(Decimal("0.01")))
        if rate is not None
        else 0.0
    )

    other_by_currency = commission_base_by_currency(rows)

    def student_name(invoice) -> str | None:
        if invoice.unit is not None:
            return invoice.unit.full_name
        return invoice.manual_student_name

    return {
        "rate": rate,
        "rate_snapshot": (
            float(record.commission_rate_snapshot)
            if record.commission_rate_snapshot is not None
            else None
        ),
        "base_total": float(base_total),
        "amount": amount,
        "other_currencies": [
            {
                "currency": currency,
                "base_total": float(total),
                "amount": (
                    float((total * Decimal(str(rate)) / 100).quantize(Decimal("0.01")))
                    if rate is not None
                    else 0.0
                ),
                "count": count,
            }
            for currency, (total, count) in other_by_currency.items()
        ],
        "paid": [
            {
                "invoice_id": row["invoice"].id,
                "invoice_no": row["invoice"].invoice_no,
                "student_name": student_name(row["invoice"]),
                "total": float(row["invoice"].total),
                "currency": row["invoice"].currency,
                "receipt_no": row["receipt_no"],
                "receipt_date": row["receipt_date"],
            }
            for row in rows["paid"]
        ],
        "credit_notes": [
            {
                "invoice_id": row["invoice"].id,
                "invoice_no": row["invoice"].invoice_no,
                "total": float(row["invoice"].total),
                "currency": row["invoice"].currency,
                "date": row["invoice"].issue_date or row["invoice"].period_start,
                "status": row["invoice"].status,
            }
            for row in rows["credit_notes"]
        ],
        "awaiting_payment": [
            {
                "invoice_id": row["invoice"].id,
                "invoice_no": row["invoice"].invoice_no,
                "student_name": student_name(row["invoice"]),
                "total": float(row["invoice"].total),
                "currency": row["invoice"].currency,
                "bill_month": row["invoice"].period_start.strftime("%Y-%m"),
                "status": row["invoice"].status,
            }
            for row in rows["awaiting"]
        ],
    }


@router.patch("/{record_id}", response_model=PayrollRecordOut)
async def update_payroll_record(
    record_id: uuid.UUID, body: PayrollRecordUpdate, admin: AdminOnly, db: DB
) -> PayrollRecordOut:
    result = await db.execute(
        select(PayrollRecord)
        .options(selectinload(PayrollRecord.unit))
        .where(PayrollRecord.id == record_id)
    )
    record = result.scalar_one_or_none()
    if not record:
        raise HTTPException(status_code=404, detail="Payroll record not found")
    if record.unit is not None:
        await require_team(db, admin, record.unit.registered_location_id)

    update_data = body.model_dump(exclude_unset=True)
    old_status = record.status

    if "cheque_number" in update_data and isinstance(update_data["cheque_number"], str):
        update_data["cheque_number"] = update_data["cheque_number"].strip() or None

    if "status" in update_data:
        new_status = update_data["status"]
        if not can_transition_payroll_status(record.status, new_status):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Cannot change payroll status from '{record.status}' to '{new_status}'"
                ),
            )

    # Approval logic: when status changes to approved
    if update_data.get("status") == PayrollStatus.approved.value:
        update_data["approval_date"] = datetime.now(timezone.utc)
        update_data["approved_by_user_id"] = admin.id

    # Payment logic: when status changes to paid
    if update_data.get("status") == PayrollStatus.paid.value:
        update_data["payment_date"] = datetime.now(timezone.utc)

    update_data.pop("gross_pay", None)
    update_data.pop("net_pay", None)
    update_data.pop("commission_pay", None)  # generator-owned; never client-set
    should_recompute = any(
        field in update_data
        for field in ("adjustment_1", "adjustment_2", "base_salary", "overtime_pay", "holiday_pay")
    )

    old_values = {field: getattr(record, field) for field in update_data}
    if should_recompute:
        old_values.update(gross_pay=record.gross_pay, net_pay=record.net_pay)
    for field, value in update_data.items():
        setattr(record, field, value)
    if should_recompute:
        _recompute_payroll_totals(record)

    if record.status == PayrollStatus.paid.value:
        cheque = _money(record.cheque_amount)
        cash = _money(record.cash_amount)
        if cheque + cash != _money(record.net_pay):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Cheque + cash must equal net pay",
            )

    await db.commit()
    await db.refresh(record)
    if update_data:
        new_values = dict(update_data)
        if should_recompute:
            new_values.update(gross_pay=record.gross_pay, net_pay=record.net_pay)
        if record.status != old_status:
            description = f"Changed payroll record {record_id} status from {old_status} to {record.status}"
        else:
            description = f"Edited payroll record {record_id}"
        await audit_log_svc.log_audit(
            db,
            user_id=admin.id,
            action="UPDATE",
            table_name="payroll_records",
            record_id=record_id,
            old_values=old_values,
            new_values=new_values,
            description=description,
        )
    result = await db.execute(
        select(PayrollRecord)
        .options(selectinload(PayrollRecord.unit))
        .where(PayrollRecord.id == record.id)
    )
    return _record_to_out(result.scalar_one())


@router.post("/generate", status_code=status.HTTP_200_OK)
async def generate_payroll_records(
    admin: AdminOnly,
    db: DB,
    year: int,
    month: int,
    unit_type: str | None = "staff",
    unit_ids: list[uuid.UUID] | None = Query(default=None),
) -> dict:
    """Manually generate payroll records for a month from attendance summaries.

    Admin selects year/month (and optionally specific units) → system
    aggregates daily attendance summaries per unit and inserts/updates
    payroll records, calculating pay from staff pay-rate fields.
    """
    if not (1 <= month <= 12):
        raise HTTPException(status_code=422, detail="month must be 1-12")

    teams = await assigned_team_ids(db, admin)
    if teams is not None:
        allowed = set((await db.scalars(
            select(Unit.id).where(team_filter(Unit.registered_location_id, teams))
        )).all())
        if unit_ids is None:
            unit_ids = list(allowed)
        elif any(unit_id not in allowed for unit_id in unit_ids):
            raise HTTPException(status_code=403, detail="Not assigned to this team")
        if not unit_ids:
            return {"created": 0, "updated": 0, "skipped": 0}

    await acquire_generate_lock(db, "payroll")
    stale = await detect_stale_summary_units(
        db, year=year, month=month, unit_type=unit_type, unit_ids=unit_ids
    )
    if stale:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": (
                    "Attendance summaries are stale. Generate attendance summaries "
                    "for this month, then run payroll again."
                ),
                "stale_summaries": stale,
            },
        )

    result = await generate_monthly_payroll(
        db, year=year, month=month, unit_type=unit_type, unit_ids=unit_ids
    )

    stale_count = len(result.get("stale_summaries") or [])
    stale_note = f", {stale_count} stale summaries" if stale_count else ""
    await audit_log_svc.log_audit(
        db,
        user_id=admin.id,
        action="DATA_EXPORT",
        table_name="payroll_records",
        description=f"Generated payroll records for {year}-{month:02d}: {result['created']} created, {result['updated']} updated, {result['skipped']} skipped{stale_note}",
    )

    return result


@router.delete("/{record_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_payroll_record(record_id: uuid.UUID, admin: AdminOnly, db: DB) -> None:
    result = await db.execute(
        select(PayrollRecord)
        .options(selectinload(PayrollRecord.unit))
        .where(PayrollRecord.id == record_id)
    )
    record = result.scalar_one_or_none()
    if not record:
        raise HTTPException(status_code=404, detail="Payroll record not found")
    if admin.role != "superadmin":
        if record.unit is None:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not assigned to this team")
        await require_team(db, admin, record.unit.registered_location_id)
    await db.delete(record)
    await db.commit()
