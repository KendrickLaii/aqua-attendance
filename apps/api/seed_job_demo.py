"""Load the CCTH AFRC Excel into the local Job Management tables.

Reads sheet 5 (engagements) and sheet 3 (the worked example). Safe to run again.
Everything it makes is marked as demo: team "Demo Team" (CCTH-DEMO), units
CCTH-DEMO-*, names ending in "(Demo)", job codes DEMO-*, and logins demo.*.
Only rows it created are replaced, including the older CCTH-*/JM-* demo.

    python seed_job_demo.py path/to/template.xlsx            # local only
    python seed_job_demo.py path/to/template.xlsx --server   # a shared server
    python seed_job_demo.py --remove [--server]              # delete the demo

Local: password demo1234, admin is May Wong and superadmin is Kenneth Ho.
--server: admin and superadmin are left alone, demo.may and demo.kenneth log
in as those two people, and every demo.* login gets one random password.
This week has submitted rows, so Daily Timesheet, Approvals and All
Timesheets are not empty. Older Excel rows stay in March to May 2026.
"""

import argparse
import asyncio
import secrets
import uuid
from urllib.parse import urlparse
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

import openpyxl
from sqlalchemy import delete, or_, select

from app.config import settings
from app.database import async_session_factory
from app.models.job import Job
from app.models.job_list_item import JobListItem
from app.models.location import Location
from app.models.staff_profile import StaffProfile
from app.models.student_profile import StudentProfile
from app.models.timesheet_entry import TimesheetEntry
from app.models.unit import Unit
from app.models.user import User
from app.models.user_location import UserLocation
from app.services.auth import hash_password
from app.services.job_lists import ensure_job_lists_seeded

LOCAL_PASSWORD = "demo1234"
LOCAL_HOSTS = {"localhost", "127.0.0.1"}
TEAM_CODE = "CCTH-DEMO"
OLD_TEAM_CODES = ("CCTH", "JM-HK")
UNIT_PREFIX = "CCTH-DEMO-"
JOB_PREFIX = "DEMO-"
DEMO = " (Demo)"
DEMO_NOTE = "Demo data from the AFRC Excel template. Safe to delete."

STAFF = (
    ("CCTH-DEMO-RC", "Raymond Chan", "Partner / Practising Director", "demo.raymond", "admin", "David Kwok"),
    ("CCTH-DEMO-GL", "Grace Lam", "EQCR / Technical Partner", "demo.grace", "user", "David Kwok"),
    ("CCTH-DEMO-DK", "David Kwok", "Partner / Practising Director", "demo.david", "user", "Grace Lam"),
    ("CCTH-DEMO-KH", "Kenneth Ho", "Audit Manager", "demo.kenneth", "user", "Raymond Chan"),
    ("CCTH-DEMO-IL", "Iris Leung", "Audit Manager", "demo.iris", "user", "Raymond Chan"),
    ("CCTH-DEMO-MW", "May Wong", "Audit Senior", "demo.may", "user", "Kenneth Ho"),
    ("CCTH-DEMO-JL", "Jason Leung", "Audit Assistant II", "demo.jason", "user", "Kenneth Ho"),
)
DEMO_USERNAMES = [row[3] for row in STAFF]


def _is_demo_user():
    return or_(User.username.like("jm.%"), User.username.like("ccth.%"), User.username.in_(DEMO_USERNAMES))


def _day(value) -> date | None:
    if value is None or isinstance(value, str):
        return None
    return value.date() if isinstance(value, datetime) else value


def _stamp(value) -> datetime | None:
    day = _day(value)
    return datetime(day.year, day.month, day.day, tzinfo=timezone.utc) if day else None


def _read_excel(path: Path):
    book = openpyxl.load_workbook(path, data_only=False)
    master = []
    sheet = book["5_Engagement_Master"]
    for row in sheet.iter_rows(min_row=5, max_row=sheet.max_row, max_col=12):
        code = row[0].value
        category = row[3].value
        if not code or category not in ("PIE (Listed)", "Non-PIE"):
            continue
        master.append({
            "code": code,
            "client_code": row[1].value,
            "company": row[2].value,
            "pie": category == "PIE (Listed)",
            "stock": None if row[4].value in (None, "N/A") else str(row[4].value),
            "engagement": row[5].value,
            "fye": None if row[6].value in (None, "N/A") else str(row[6].value),
            "partner": row[7].value,
            "eqr": None if row[8].value in (None, "N/A") else row[8].value,
            "manager": row[9].value,
            "budget": row[10].value,
            "report_date": _day(row[11].value),
        })
    lines = []
    demo = book["3_Staff_Mgr_Partner_Demo"]
    for row in demo.iter_rows(min_row=8, max_row=32, max_col=21):
        if row[0].value is None:
            continue
        lines.append({
            "name": row[0].value,
            "date": _day(row[2].value),
            "category": row[4].value,
            "eng": row[5].value,
            "role": row[10].value,
            "phase": row[11].value,
            "desc": row[12].value,
            "loc": row[13].value,
            "normal": row[14].value or 0,
            "ot": row[15].value or 0,
            "submitted": _stamp(row[17].value),
            "approver": str(row[18].value or "").split(" (")[0],
            "approved": _stamp(row[19].value),
            "hr": row[20].value,
        })
    return master, lines


async def _wipe(db, team_ids: list[uuid.UUID]) -> None:
    units = list((await db.scalars(select(Unit).where(or_(Unit.code.like("JM-%"), Unit.code.like("CCTH-%"))))).all())
    unit_ids = [unit.id for unit in units]
    if unit_ids:
        await db.execute(delete(TimesheetEntry).where(TimesheetEntry.staff_unit_id.in_(unit_ids)))
    if team_ids:
        await db.execute(delete(TimesheetEntry).where(
            TimesheetEntry.job_id.in_(select(Job.id).where(Job.location_id.in_(team_ids)))
        ))
        await db.execute(delete(Job).where(Job.location_id.in_(team_ids)))
    await db.execute(delete(UserLocation).where(UserLocation.user_id.in_(select(User.id).where(_is_demo_user()))))
    await db.execute(delete(User).where(_is_demo_user()))
    if unit_ids:
        linked = (await db.scalars(select(User).where(User.staff_unit_id.in_(unit_ids)))).all()
        for account in linked:
            account.staff_unit_id = None
        await db.execute(delete(StaffProfile).where(StaffProfile.id.in_(unit_ids)))
        await db.execute(delete(StudentProfile).where(StudentProfile.id.in_(unit_ids)))
    await db.flush()
    if unit_ids:
        await db.execute(delete(Unit).where(Unit.id.in_(unit_ids)))


def _check_target(server: bool) -> None:
    host = urlparse(settings.DATABASE_URL).hostname
    if not server and host not in LOCAL_HOSTS:
        raise SystemExit(f"The database is on {host}. Add --server to run this on a shared server.")


async def _demo_teams(db) -> list[Location]:
    codes = [TEAM_CODE, *OLD_TEAM_CODES]
    return list((await db.scalars(select(Location).where(Location.code.in_(codes)))).all())


async def _drop_teams(db, teams: list[Location]) -> None:
    for team in teams:
        await db.execute(delete(UserLocation).where(UserLocation.location_id == team.id))
        await db.delete(team)
    await db.flush()


async def remove_demo() -> None:
    async with async_session_factory() as db:
        teams = await _demo_teams(db)
        await _wipe(db, [team.id for team in teams])
        await _drop_teams(db, teams)
        await db.commit()
    print("Removed the Job Management demo: Demo Team, CCTH-DEMO-* staff and clients, demo.* logins, their jobs and timesheets.")


async def main(path: Path, server: bool) -> None:
    if not path.exists():
        raise SystemExit(f"Excel not found: {path}")
    master, lines = _read_excel(path)
    plain_password = secrets.token_urlsafe(9) if server else LOCAL_PASSWORD
    async with async_session_factory() as db:
        await ensure_job_lists_seeded(db)
        teams = await _demo_teams(db)
        await _wipe(db, [team.id for team in teams])
        await _drop_teams(db, [item for item in teams if item.code != TEAM_CODE])
        team = next((item for item in teams if item.code == TEAM_CODE), None)
        if team is None:
            team = Location(
                code=TEAM_CODE, name_zh="示範團隊", name_en="Demo Team",
                location_type="office", is_active=True, notes=DEMO_NOTE,
            )
            db.add(team)
            await db.flush()

        lists = list((await db.scalars(select(JobListItem))).all())

        def by_label(list_key: str, label: str) -> JobListItem:
            for row in lists:
                if row.list_key == list_key and row.label == label:
                    return row
            raise SystemExit(f"Missing {list_key} {label!r}. Open Lists once so the defaults are seeded.")

        people: dict[str, Unit] = {}
        for code, name, _grade, _user, _role, _approver in STAFF:
            unit = Unit(
                id=uuid.uuid4(), code=code, full_name=f"{name}{DEMO}", unit_type="staff",
                is_active=True, status="active", registered_location_id=team.id,
            )
            people[name] = unit
            db.add(unit)
        await db.flush()
        for code, name, grade, _user, _role, _approver in STAFF:
            db.add(StaffProfile(id=people[name].id, audit_grade_id=by_label("grade", grade).id, position=grade))
        await db.flush()
        profiles = {
            row.id: row
            for row in (await db.scalars(select(StaffProfile).where(StaffProfile.id.in_([u.id for u in people.values()])))).all()
        }
        for _code, name, _grade, _user, _role, approver_name in STAFF:
            profiles[people[name].id].default_approver_id = people[approver_name].id

        password = hash_password(plain_password)
        borrowed = () if server else ("May Wong", "Kenneth Ho")
        for _code, name, _grade, username, role, _approver in STAFF:
            # Locally admin owns May Wong and superadmin owns Kenneth Ho. One login per staff.
            user = User(
                username=username,
                email=f"{username}@demo.local",
                hashed_password=password,
                full_name=f"{name}{DEMO}",
                role=role,
                staff_unit_id=None if name in borrowed else people[name].id,
            )
            db.add(user)
            await db.flush()
            db.add(UserLocation(user_id=user.id, location_id=team.id))

        async def link_login(username: str, person: str) -> None:
            account = await db.scalar(select(User).where(User.username == username))
            if account is None:
                return
            account.staff_unit_id = people[person].id
            linked = await db.scalar(
                select(UserLocation).where(UserLocation.user_id == account.id, UserLocation.location_id == team.id)
            )
            if linked is None:
                db.add(UserLocation(user_id=account.id, location_id=team.id))

        if not server:
            await link_login("admin", "May Wong")
            await link_login("superadmin", "Kenneth Ho")

        clients: dict[str, Unit] = {}
        listings: dict[str, dict] = {}
        for row in master:
            current = listings.get(row["client_code"])
            if current is None or (row["pie"] and not current["pie"]):
                listings[row["client_code"]] = {"pie": row["pie"], "stock": row["stock"]}
        for row in master:
            if row["client_code"] in clients:
                continue
            client = Unit(
                id=uuid.uuid4(),
                code=f"{UNIT_PREFIX}{row['client_code']}",
                full_name=f"{row['company']}{DEMO}",
                unit_type="student",
                is_active=True,
                status="active",
                registered_location_id=team.id,
            )
            clients[row["client_code"]] = client
            db.add(client)
        await db.flush()
        for code, client in clients.items():
            meta = listings[code]
            db.add(StudentProfile(
                id=client.id,
                entity_category="pie" if meta["pie"] else "non_pie",
                stock_code=meta["stock"],
            ))
        await db.flush()

        def person_id(name: str | None) -> uuid.UUID | None:
            return people[name].id if name in people else None

        jobs: dict[str, Job] = {}
        for row in master:
            job = Job(
                location_id=team.id,
                client_id=clients[row["client_code"]].id,
                code=f"{JOB_PREFIX}{row['code']}",
                engagement=row["engagement"],
                notes=DEMO_NOTE,
                entity_category="pie" if row["pie"] else "non_pie",
                stock_code=row["stock"],
                year_end=row["fye"],
                partner_id=person_id(row["partner"]),
                eqr_id=person_id(row["eqr"]),
                manager_id=person_id(row["manager"]),
                budget_hours=Decimal(str(row["budget"])) if row["budget"] else None,
                report_date=row["report_date"],
                status="active",
            )
            jobs[row["code"]] = job
            db.add(job)
        await db.flush()

        for line in lines:
            category = by_label("category", line["category"])
            activity_id = None
            job_id = None
            if category.is_chargeable and line["eng"] in jobs:
                job_id = jobs[line["eng"]].id
            elif line["eng"]:
                activity = next((row for row in lists if row.list_key == "activity" and row.code == line["eng"]), None)
                activity_id = activity.id if activity else None
            db.add(TimesheetEntry(
                staff_unit_id=people[line["name"]].id,
                work_date=line["date"],
                category_id=category.id,
                job_id=job_id,
                activity_id=activity_id,
                role_id=by_label("role", line["role"]).id,
                phase_id=by_label("phase", line["phase"]).id,
                work_location_id=by_label("location", line["loc"]).id if line["loc"] else None,
                audit_grade_id=profiles[people[line["name"]].id].audit_grade_id,
                normal_hours=Decimal(str(line["normal"])),
                ot_hours=Decimal(str(line["ot"])),
                description=line["desc"],
                status="queried" if line["hr"] == "Queried" else "approved",
                submitted_at=line["submitted"],
                approver_unit_id=person_id(line["approver"]),
                reviewed_at=line["approved"],
                review_note="Phase 3 fieldwork after the audit report date." if line["hr"] == "Queried" else None,
                hr_status_id=by_label("hr_status", line["hr"]).id if line["hr"] else None,
            ))

        demo_job = max(jobs.values(), key=lambda job: job.report_date or date.min)
        chargeable = by_label("category", "Chargeable - Audit & Assurance")
        senior = by_label("role", "Audit Senior / In-Charge")
        assistant = by_label("role", "Audit Assistant / Staff")
        manager_role = by_label("role", "Engagement Manager")
        assembly = by_label("phase", "6 - File Assembly / Archiving (HKSA 230)")
        office = by_label("location", "HK Office")
        submitted_at = datetime(2026, 12, 10, 1, 0, tzinfo=timezone.utc)
        current_week = (
            ("May Wong", date(2026, 12, 7), senior, "8", "1.5", "submitted", "Kenneth Ho", "File assembly of revenue section (WP D01-D04)"),
            ("May Wong", date(2026, 12, 8), senior, "7.5", "0", "submitted", "Kenneth Ho", "File assembly of bank confirms (WP C01)"),
            ("May Wong", date(2026, 12, 9), senior, "8", "0", "draft", None, "File assembly still in draft (WP F02)"),
            ("Jason Leung", date(2026, 12, 7), assistant, "8", "0", "submitted", "Kenneth Ho", "Indexing receivable confirms (WP C02)"),
            ("Kenneth Ho", date(2026, 12, 7), manager_role, "6", "0", "submitted", "Raymond Chan", "Review of the assembled revenue file (WP D01-D08)"),
            ("Kenneth Ho", date(2026, 12, 8), manager_role, "4", "0", "submitted", "Raymond Chan", "Completion file review with the partner (WP B01)"),
        )
        for name, work_date, role, normal, ot, row_status, approver, desc in current_week:
            db.add(TimesheetEntry(
                staff_unit_id=people[name].id,
                work_date=work_date,
                category_id=chargeable.id,
                job_id=demo_job.id,
                role_id=role.id,
                phase_id=assembly.id,
                work_location_id=office.id,
                audit_grade_id=profiles[people[name].id].audit_grade_id,
                normal_hours=Decimal(normal),
                ot_hours=Decimal(ot),
                description=desc,
                status=row_status,
                submitted_at=submitted_at if row_status == "submitted" else None,
                approver_unit_id=person_id(approver) if approver else None,
            ))
        await db.commit()
        print(f"Loaded {len(master)} engagements and {len(lines) + len(current_week)} timesheet rows.")
        print(f"Team: Demo Team ({TEAM_CODE}). Password for demo.* accounts: {plain_password}")
        print(f"This week's rows use {demo_job.code}. Daily Timesheet is the week of 2026-12-07.")
        staff_login, manager_login = ("demo.may", "demo.kenneth") if server else ("admin", "superadmin")
        print(f"{staff_login} is May Wong (staff). {manager_login} is Kenneth Ho (manager).")
        print("Approvals for Kenneth shows May and Jason waiting.")
        print("Kenneth's grade (Audit Manager) manages the team: he sees All Timesheets and can fill in for May.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("excel", nargs="?", type=Path, help="CCTH_AFRC_Daily_Timesheet_Template.xlsx")
    parser.add_argument("--server", action="store_true", help="run on a shared server without touching admin or superadmin")
    parser.add_argument("--remove", action="store_true", help="delete the demo instead of loading it")
    args = parser.parse_args()
    _check_target(args.server)
    if args.remove:
        asyncio.run(remove_demo())
    elif args.excel is None:
        parser.error("give the path to the Excel template")
    else:
        asyncio.run(main(args.excel, args.server))
