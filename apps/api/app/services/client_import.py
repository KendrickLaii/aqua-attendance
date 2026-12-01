"""CPA client import from a DRJ customer-list workbook.

This version always registers new clients at the DRJ team and allows scanning
at DRJA and DRJ. Existing client codes are updated in place and keep their team.
"""

from __future__ import annotations

import io
from dataclasses import dataclass, field

from fastapi import HTTPException, status
from openpyxl import load_workbook
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.location import Location
from app.models.unit import Unit

REGISTERED_LOCATION_LABEL = "DRJ"
SCAN_LOCATION_LABELS = ("DRJA", "DRJ")

_HEADER_FIELDS = {
    "customer id": "code",
    "customer name": "name",
    "contact": "contact",
    "telephone 1": "phone",
    "bill to address 1": "address1",
    "bill to address 2": "address2",
}

# A 39-character name that still ends on one of these is treated as complete.
_COMPLETE_NAME_ENDINGS = (
    "limited",
    "ltd",
    "ltd.",
    "company",
    "co.",
    "co",
    "inc",
    "inc.",
    "llp",
    "lp",
    "group",
    "holdings",
    "corp",
    "corporation",
)

_CODE_LIMIT = 100
_NAME_LIMIT = 255
_PHONE_LIMIT = 50
_ADDRESS_LIMIT = 500
_LOOKUP_CHUNK = 500


@dataclass
class ImportIssue:
    excel_row: int
    code: str | None
    name: str | None
    level: str
    message: str
    will_import: bool


@dataclass
class PreparedRow:
    excel_row: int
    code: str
    name: str
    phone: str | None
    address: str | None
    remarks: str | None
    action: str
    issues: list[ImportIssue] = field(default_factory=list)


@dataclass
class ImportPlan:
    registered: Location
    scan_locations: list[Location]
    rows: list[PreparedRow]
    created: int
    updated: int
    skipped: int


def _cell_text(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    if isinstance(value, str):
        return value.strip()
    return str(value).strip()


def _normalize_header(value: object) -> str:
    return " ".join(_cell_text(value).casefold().split())


def _join_address(first: str, second: str) -> str | None:
    parts = [part for part in (first, second) if part]
    if not parts:
        return None
    return " ".join(parts)


def name_looks_cut_off(name: str) -> bool:
    """True when the export stopped on the 39th character in the middle of a word."""
    if len(name) != 39:
        return False
    folded = name.casefold()
    return not folded.endswith(_COMPLETE_NAME_ENDINGS)


def phone_looks_scientific(phone: str) -> bool:
    compact = phone.replace(" ", "").casefold()
    return "e+" in compact or "e-" in compact


def _read_sheet_rows(payload: bytes) -> list[tuple[object, ...]]:
    try:
        workbook = load_workbook(io.BytesIO(payload), read_only=True, data_only=True)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Upload an .xlsx customer list",
        ) from exc
    try:
        sheet = workbook.active
        if sheet is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="The workbook has no sheet",
            )
        return [tuple(row) for row in sheet.iter_rows(values_only=True)]
    finally:
        workbook.close()


def _header_map(rows: list[tuple[object, ...]]) -> tuple[int, dict[str, int]]:
    for index, row in enumerate(rows[:15]):
        found: dict[str, int] = {}
        for column, cell in enumerate(row):
            key = _HEADER_FIELDS.get(_normalize_header(cell))
            if key and key not in found:
                found[key] = column
        if set(_HEADER_FIELDS.values()) <= set(found):
            return index, found
    raise HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        detail="Customer list header was not found",
    )


def parse_customer_list(payload: bytes) -> list[PreparedRow]:
    rows = _read_sheet_rows(payload)
    header_index, columns = _header_map(rows)
    parsed: list[PreparedRow] = []
    seen_codes: set[str] = set()

    for offset, row in enumerate(rows[header_index + 1 :], start=header_index + 2):
        def cell(field_name: str) -> str:
            column = columns[field_name]
            if column >= len(row):
                return ""
            return _cell_text(row[column])

        code = cell("code")
        name = cell("name")
        contact = cell("contact")
        phone = cell("phone")
        address = _join_address(cell("address1"), cell("address2"))
        if not any((code, name, contact, phone, address)):
            continue

        issues: list[tuple[str, str, bool]] = []
        if not code or not name:
            issues.append(("error", "Customer ID and customer name are both required", True))
        if code and len(code) > _CODE_LIMIT:
            issues.append(("error", "Customer ID is longer than 100 characters", True))
        if name and len(name) > _NAME_LIMIT:
            issues.append(("error", "Customer name is longer than 255 characters", True))
        if phone and len(phone) > _PHONE_LIMIT:
            issues.append(("error", "Telephone is longer than 50 characters", True))
        if address and len(address) > _ADDRESS_LIMIT:
            issues.append(("error", "Address is longer than 500 characters", True))
        if code and code in seen_codes:
            issues.append(("error", "Duplicate customer ID in this file", True))
        if name and name_looks_cut_off(name):
            issues.append(("warning", "Name looks cut off at 39 characters", False))
        if code and not code.isalnum():
            issues.append(("error", "Customer ID is not a normal code", False))
        if phone and phone_looks_scientific(phone):
            issues.append(("error", "Telephone was stored as scientific notation", False))

        blocked = any(item[2] for item in issues)
        if code and not blocked:
            seen_codes.add(code)

        parsed.append(
            PreparedRow(
                excel_row=offset,
                code=code,
                name=name,
                phone=phone or None,
                address=address,
                remarks=contact or None,
                action="skip" if blocked else "create",
                issues=[
                    ImportIssue(
                        excel_row=offset,
                        code=code or None,
                        name=name or None,
                        level=level,
                        message=message,
                        will_import=not blocked,
                    )
                    for level, message, _blocks in issues
                ],
            )
        )
    return parsed


def _location_matches(location: Location, label: str) -> bool:
    wanted = label.casefold()
    for value in (location.code, location.name_en, location.name_zh):
        if value and value.strip().casefold() == wanted:
            return True
    return False


async def resolve_drj_locations(db: AsyncSession) -> tuple[Location, list[Location]]:
    result = await db.execute(select(Location))
    locations = list(result.scalars().all())

    def one(label: str) -> Location:
        hits = [location for location in locations if _location_matches(location, label)]
        if not hits:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Location {label} was not found",
            )
        if len(hits) > 1:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"More than one location matches {label}",
            )
        if not hits[0].is_active:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Location {label} is inactive",
            )
        return hits[0]

    registered = one(REGISTERED_LOCATION_LABEL)
    scan_locations = [one(label) for label in SCAN_LOCATION_LABELS]
    return registered, scan_locations


async def _units_by_code(db: AsyncSession, codes: list[str]) -> dict[str, Unit]:
    found: dict[str, Unit] = {}
    for start in range(0, len(codes), _LOOKUP_CHUNK):
        chunk = codes[start : start + _LOOKUP_CHUNK]
        result = await db.execute(select(Unit).where(Unit.code.in_(chunk)))
        for unit in result.scalars().all():
            found[unit.code] = unit
    return found


async def build_import_plan(db: AsyncSession, payload: bytes) -> ImportPlan:
    registered, scan_locations = await resolve_drj_locations(db)
    rows = parse_customer_list(payload)
    importable = [row for row in rows if row.action != "skip" and row.code]
    existing = await _units_by_code(db, [row.code for row in importable])

    created = 0
    updated = 0
    skipped = 0
    for row in rows:
        if row.action == "skip":
            skipped += 1
            continue
        current = existing.get(row.code)
        if current is None:
            row.action = "create"
            created += 1
            continue
        if current.unit_type != "student":
            row.action = "skip"
            skipped += 1
            for issue in row.issues:
                issue.will_import = False
            row.issues.append(
                ImportIssue(
                    excel_row=row.excel_row,
                    code=row.code,
                    name=row.name,
                    level="error",
                    message="This code belongs to a staff record and was not imported",
                    will_import=False,
                )
            )
            continue
        row.action = "update"
        updated += 1

    return ImportPlan(
        registered=registered,
        scan_locations=scan_locations,
        rows=rows,
        created=created,
        updated=updated,
        skipped=skipped,
    )


async def apply_import_plan(db: AsyncSession, plan: ImportPlan) -> None:
    """Insert and update clients. Caller commits."""
    codes = [row.code for row in plan.rows if row.action in {"create", "update"}]
    existing = await _units_by_code(db, codes)
    for row in plan.rows:
        if row.action == "skip":
            continue
        current = existing.get(row.code)
        if row.action == "update" and current is not None and current.unit_type == "student":
            current.full_name = row.name
            current.phone = row.phone
            current.address = row.address
            if row.remarks is not None:
                current.remarks = row.remarks
            continue
        if current is not None:
            continue
        unit = Unit(
            code=row.code,
            full_name=row.name,
            unit_type="student",
            is_active=True,
            status="active",
            registered_location_id=plan.registered.id,
            phone=row.phone,
            address=row.address,
            remarks=row.remarks,
        )
        unit.scan_locations = list(plan.scan_locations)
        db.add(unit)
