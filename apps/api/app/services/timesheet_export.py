"""Excel export of All Timesheets, in the column order of the AFRC template."""

from datetime import datetime
from io import BytesIO

from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from app.attendance_tz import attendance_date
from app.schemas.timesheet import TimesheetEntryOut
from app.services.timesheets import person_name

XLSX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

HEADERS = (
    "Status", "Staff / Partner ID", "Staff / Partner Name", "Firm Grade", "Work Date", "Day", "Time Category",
    "Engagement / Activity ID", "Client Code", "Company / Non-Chargeable Name", "PIE / Non-PIE (AFRC)",
    "Engagement Type & Period", "Role on Engagement", "Audit Phase (AFRC Annex D)",
    "Work Performed / Audit Area & WP Ref", "Work Location", "Normal Hours", "Overtime (OT) Hours",
    "Total Actual Hours", "Monday Submission Date", "Approved By (Mgr / EP / QMP)", "Approval Date",
    "Review Note", "HR / Admin Verified", "HR Reviewed By", "HR Review Date", "HR Note",
    "Entered / Edited / Submitted By", "AFRC Compliance Check",
)
WIDE = {"Staff / Partner Name": 30, "Work Performed / Audit Area & WP Ref": 50, "AFRC Compliance Check": 50}


def _day(value: datetime | None):
    return attendance_date(value) if value else None


def compliance_check_label(row: TimesheetEntryOut) -> str:
    if row.alerts:
        return "; ".join(a.message for a in row.alerts)
    if row.status == "approved" and row.hr_status is not None and row.hr_status.system_key == "verified":
        return "Pass"
    return "Pending"


def _approved_by(row: TimesheetEntryOut) -> str:
    if row.status == "approved":
        user = row.reviewed_by
        return row.reviewed_by_name or ((user.full_name or user.username) if user else "")
    names = " / ".join(person_name(p) for p in row.approvers) or "Admin"
    return f"{names} (pending)"


def _row(row: TimesheetEntryOut) -> list:
    job = row.job
    client = job.client if job else None
    def label(ref, empty=""):
        return ref.label if ref else empty

    on_behalf = "; ".join(
        f"{verb} by {name}"
        for verb, name in (("Entered", row.entered_by_name), ("Edited", row.edited_by_name),
                           ("Submitted", row.submitted_by_name))
        if name
    )
    return [
        row.status.capitalize(),
        row.staff.code if row.staff else "",
        person_name(row.staff),
        label(row.audit_grade),
        row.work_date,
        row.work_date.strftime("%a"),
        label(row.category),
        job.code if job else (row.activity.code if row.activity else ""),
        client.code if client else "",
        client.full_name if client else label(row.activity),
        ("PIE (Listed)" if job.entity_category == "pie" else "Non-PIE") if job else "N/A",
        job.engagement if job else "N/A",
        label(row.role, "N/A - Non-Chargeable"),
        label(row.phase, "N/A - Non-Chargeable"),
        row.description or "",
        label(row.work_location),
        row.normal_hours,
        row.ot_hours,
        row.total_hours,
        _day(row.first_submitted_at or row.submitted_at),
        _approved_by(row),
        _day(row.reviewed_at) if row.status == "approved" else None,
        row.review_note or "",
        label(row.hr_status),
        row.hr_reviewed_by_name or "",
        _day(row.hr_reviewed_at),
        row.hr_note or "",
        on_behalf,
        compliance_check_label(row),
    ]


def build_workbook(rows: list[TimesheetEntryOut]) -> bytes:
    book = Workbook(write_only=True)
    sheet = book.create_sheet("Timesheets")
    sheet.freeze_panes = "D2"
    for index, header in enumerate(HEADERS, 1):
        sheet.column_dimensions[get_column_letter(index)].width = WIDE.get(header, 18)
    sheet.auto_filter.ref = f"A1:{get_column_letter(len(HEADERS))}{len(rows) + 1}"

    head = []
    for header in HEADERS:
        cell = WriteOnlyCell(sheet, value=header)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F3864")
        head.append(cell)
    sheet.append(head)

    for row in rows:
        cells = []
        for value in _row(row):
            cell = WriteOnlyCell(sheet, value=value)
            if isinstance(value, str):
                # Typed text must never run as a formula.
                cell.data_type = "s"
            elif isinstance(value, float):
                cell.number_format = "0.0"
            elif value is not None:
                cell.number_format = "yyyy-mm-dd"
            cells.append(cell)
        sheet.append(cells)

    out = BytesIO()
    book.save(out)
    return out.getvalue()
