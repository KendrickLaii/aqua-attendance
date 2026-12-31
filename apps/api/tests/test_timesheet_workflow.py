import uuid
from datetime import date, datetime, timedelta, timezone
from io import BytesIO

import pytest
from fastapi import HTTPException
from httpx import AsyncClient
from openpyxl import load_workbook

from app.attendance_tz import attendance_today
from app.config import settings
from app.models.timesheet_entry import TimesheetEntry
from app.services import timesheets as svc
from tests.conftest import TestSessionLocal
from tests.test_jobs import _h, _login, _team, _unit
from tests.test_timesheet_review import _submitted_line
from tests.test_timesheets import _chargeable, _grade, _login_as_staff, _setup

WEEK = {"date_from": "2026-03-09", "date_to": "2026-03-15"}


async def _account(client, gm, team, staff=None, role="user", **extra):
    name = f"wf_{uuid.uuid4().hex[:8]}"
    created = await client.post("/api/users", json={
        "username": name, "email": f"{name}@test.com", "password": "secret1", "full_name": name,
        "role": role, "location_ids": [team], "staff_unit_id": staff["id"] if staff else None, **extra,
    }, headers=_h(gm))
    assert created.status_code == 201, created.text
    token = (await client.post("/api/auth/login", json={"username": name, "password": "secret1"})).json()["access_token"]
    return created.json(), token


async def _post(client, path, token, body, expect=200):
    resp = await client.post(f"/api/timesheets/{path}", json=body, headers=_h(token))
    assert resp.status_code == expect, resp.text
    return resp.json()


async def _get(client, path, token, expect=200, **params):
    resp = await client.get(f"/api/timesheets/{path}", params=params, headers=_h(token))
    assert resp.status_code == expect, resp.text
    return resp.json()


async def test_any_approver_across_teams(client: AsyncClient):
    ctx = await _setup(client)
    gm = ctx["gm"]
    other_team = await _team(client, gm, "Head Office")
    boss = await _unit(client, gm, other_team, "staff", "Boss")
    boss_token = await _login_as_staff(client, gm, other_team, boss)
    second_token = await _login_as_staff(client, gm, ctx["team"], ctx["approver"])

    # The job manager has no login, so the line falls through to both approvers.
    ids = [ctx["approver"]["id"], boss["id"]]
    saved = await client.patch(f"/api/staff-profiles/{ctx['staff']['id']}", json={"approver_ids": ids}, headers=_h(gm))
    assert saved.json()["approver_ids"] == ids
    assert saved.json()["default_approver_id"] == ids[0]

    line = await _submitted_line(client, ctx)
    assert [a["id"] for a in line["approvers"]] == ids
    for token in (boss_token, second_token):
        assert [e["id"] for e in (await _get(client, "report", token))["entries"]] == [line["id"]]

    access = await _get(client, "access", boss_token)
    assert access["can_view_team"] and access["sees_assigned_only"]
    assert [s["id"] for s in access["staff"]] == [boss["id"]]
    await _get(client, "mine", boss_token, 403, staff_unit_id=ctx["staff"]["id"], **WEEK)
    board = await _get(client, "dashboard", boss_token, **WEEK)
    assert board["totals"]["line_count"] == 1

    await _post(client, "review/approve", boss_token, {"ids": [line["id"]]})
    await _post(client, "review/query", second_token, {"ids": [line["id"]], "note": "late"}, 409)

    cleared = await client.patch(f"/api/staff-profiles/{ctx['staff']['id']}", json={"approver_ids": []}, headers=_h(gm))
    assert cleared.json()["approver_ids"] == []
    # Changing approvers later leaves submitted lines alone.
    assert (await _get(client, "report", boss_token, status="approved"))["summary"]["line_count"] == 1


async def test_directory_and_inactive_approver(client: AsyncClient):
    ctx = await _setup(client)
    other_team = await _team(client, ctx["gm"], "Elsewhere")
    _, admin = await _account(client, ctx["gm"], other_team, role="admin")
    people = {p["id"]: p for p in await _get(client, "directory", admin)}
    assert people[ctx["staff"]["id"]]["has_login"] is True
    assert people[ctx["manager"]["id"]]["has_login"] is False
    assert "email" not in people[ctx["staff"]["id"]]
    assert await _get(client, "login-links", admin) == []
    await _get(client, "directory", ctx["token"], 403)

    await client.patch(f"/api/units/{ctx['partner']['id']}", json={"is_active": False}, headers=_h(ctx["gm"]))
    resp = await client.patch(
        f"/api/staff-profiles/{ctx['staff']['id']}", json={"approver_ids": [ctx["partner"]["id"]]}, headers=_h(ctx["gm"])
    )
    assert resp.status_code == 422


async def test_hr_access_and_return_flow(client: AsyncClient):
    ctx = await _setup(client)
    gm = ctx["gm"]
    hr_team = await _team(client, gm, "HR")
    hr_staff = await _unit(client, gm, hr_team, "staff", "HR Person")
    hr_user, hr = await _account(client, gm, hr_team, hr_staff, is_hr_reviewer=True)
    _, admin = await _account(client, gm, hr_team, role="admin")
    plain, plain_token = await _account(client, gm, hr_team)

    denied = await client.patch(f"/api/users/{plain['id']}", json={"is_hr_reviewer": True}, headers=_h(admin))
    assert denied.status_code == 403
    takeover = await client.patch(f"/api/users/{hr_user['id']}", json={"password": "another1"}, headers=_h(admin))
    assert takeover.status_code == 403
    await _get(client, "hr/weeks", admin, 403, **WEEK)
    await _get(client, "hr/weeks", plain_token, 403, **WEEK)

    first = await _submitted_line(client, ctx, "2026-03-09")
    await _submitted_line(client, ctx, "2026-03-10")
    await _post(client, "review/approve", hr, {"ids": [first["id"]]}, 403)
    await _post(client, "review/approve", gm, {"ids": [first["id"]]})
    await client.patch(
        f"/api/staff-profiles/{ctx['partner']['id']}", json={"requires_timesheet": False}, headers=_h(gm)
    )

    weeks = {w["staff"]["id"]: w for w in (await _get(client, "hr/weeks", hr, location_id=ctx["team"], **WEEK))["weeks"]}
    mine = weeks[ctx["staff"]["id"]]
    assert (mine["state"], mine["ready_ids"], mine["waiting_count"]) == ("ready", [first["id"]], 1)
    assert weeks[ctx["manager"]["id"]]["state"] == "missing"
    assert ctx["partner"]["id"] not in weeks

    await _post(client, "hr/review", hr, {"ids": [first["id"]], "decision": "queried"}, 422)
    back = (await _post(client, "hr/review", hr, {"ids": [first["id"]], "decision": "queried", "note": "Fix it"}))[0]
    assert (back["status"], back["hr_note"], back["hr_reviewed_by_name"]) == ("queried", "Fix it", hr_user["full_name"])

    later = await _get(client, "mine", ctx["token"], date_from="2026-03-16", date_to="2026-03-22")
    assert later["queried_elsewhere"] == ["2026-03-09"]

    again = (await _post(client, "mine/submit", ctx["token"], WEEK))[0]
    assert again["hr_status_id"] is None and again["hr_note"] is None
    assert again["first_submitted_at"][:19] == first["first_submitted_at"][:19]

    # Own lines need the exception.
    leave = {"work_date": "2026-03-11", "category_id": ctx["categories"]["leave"]["id"],
             "activity_id": ctx["activities"]["LV-AL"]["id"], "normal_hours": 8}
    own = await _post(client, "mine", hr, leave, 201)
    await _post(client, "mine/submit", hr, WEEK)
    await _post(client, "review/approve", gm, {"ids": [own["id"]]})
    await _post(client, "hr/review", hr, {"ids": [own["id"]], "decision": "verified"}, 403)
    await client.patch(f"/api/users/{hr_user['id']}", json={"hr_can_review_own": True}, headers=_h(gm))
    await _post(client, "hr/review", hr, {"ids": [own["id"]], "decision": "verified"})
    history = await _get(client, f"entries/{own['id']}/history", hr)
    assert history[0]["action"] == "hr_verified" and history[0]["self_review"] is True
    await _get(client, f"entries/{own['id']}/history", ctx["token"], 404)

    off = await client.patch(f"/api/users/{hr_user['id']}", json={"is_hr_reviewer": False}, headers=_h(gm))
    assert off.json()["hr_can_review_own"] is False


async def test_reopen_history_and_proxy(client: AsyncClient):
    ctx = await _setup(client)
    await _grade(client, ctx["gm"], ctx["manager"], "Audit Manager")
    boss, token = await _account(client, ctx["gm"], ctx["team"], ctx["manager"])
    line = await _post(client, "mine", ctx["token"], _chargeable(ctx, "2026-03-09"), 201)
    behalf = {"staff_unit_id": ctx["staff"]["id"]}
    edited = await client.patch(
        f"/api/timesheets/mine/{line['id']}", params=behalf,
        json=_chargeable(ctx, "2026-03-09", normal_hours=5), headers=_h(token),
    )
    assert edited.json()["edited_by_name"] == boss["full_name"]
    await _post(client, "mine/submit", ctx["token"], WEEK)
    await _post(client, "review/approve", token, {"ids": [line["id"]]})
    await _post(client, "hr/review", ctx["gm"], {"ids": [line["id"]], "decision": "verified"})
    await _post(client, "review/reopen", token, {"ids": [line["id"]]}, 422)
    reopened = (await _post(client, "review/reopen", token, {"ids": [line["id"]], "note": "Wrong job"}))[0]
    assert reopened["status"] == "queried" and reopened["hr_status_id"] is None

    await client.delete(f"/api/users/{boss['id']}", headers=_h(ctx["gm"]))
    history = await _get(client, f"entries/{line['id']}/history", ctx["token"])
    assert [h["action"] for h in reversed(history)] == [
        "created", "edited", "submitted", "approved", "hr_verified", "reopened",
    ]
    assert history[0]["actor_name"] == boss["full_name"]
    assert history[-2]["changes"] == {"Normal Hours": ["6.0", "5.0"]} and history[-2]["on_behalf"]

    await client.delete(f"/api/timesheets/mine/{line['id']}", headers=_h(ctx["token"]))
    assert (await _get(client, "history", ctx["token"], **WEEK))[0]["action"] == "deleted"


async def test_paging_export_and_claim(client: AsyncClient):
    ctx = await _setup(client)
    for day in ("2026-03-09", "2026-03-10", "2026-03-11"):
        await _post(client, "mine", ctx["token"], _chargeable(ctx, day, description="=1+1"), 201)
    lines = await _post(client, "mine/submit", ctx["token"], WEEK)

    page = await _get(client, "report", ctx["gm"], scope="all", page=2, page_size=2, **WEEK)
    assert len(page["entries"]) == 1
    assert (page["summary"]["line_count"], page["summary"]["total_hours"], page["summary"]["staff_hours"]) == (3, 18, 18)

    export = await client.get("/api/timesheets/report/export", params=WEEK, headers=_h(ctx["gm"]))
    assert export.status_code == 200
    rows = list(load_workbook(BytesIO(export.content)).active.iter_rows())
    assert len(rows) == 4
    cell = rows[1][14]
    assert cell.value == "=1+1" and cell.data_type == "s"

    async with TestSessionLocal() as db:
        stale = await svc.load_entries(db, TimesheetEntry.id == uuid.UUID(lines[0]["id"]))
        await _post(client, "review/approve", ctx["gm"], {"ids": [lines[0]["id"]]})
        with pytest.raises(HTTPException) as err:
            await svc.claim(db, stale, ("submitted",))
        assert err.value.status_code == 409


async def test_firm_name_setting(client: AsyncClient):
    gm, admin = await _login(client, "superadmin"), await _login(client, "admin")
    assert (await client.put("/api/timesheets/settings", json={"firm_name": "X"}, headers=_h(admin))).status_code == 403
    await client.put("/api/timesheets/settings", json={"firm_name": " Firm Ltd "}, headers=_h(gm))
    assert (await _get(client, "access", admin))["firm_name"] == "Firm Ltd"


def test_lateness_uses_hong_kong_date_of_first_submission():
    entry = TimesheetEntry(
        id=uuid.uuid4(), staff_unit_id=uuid.uuid4(), work_date=date(2026, 3, 1), normal_hours=1, ot_hours=0,
        first_submitted_at=datetime(2026, 3, 11, 17, 0, tzinfo=timezone.utc),  # 12 March in Hong Kong
        submitted_at=datetime(2026, 3, 11, 17, 0, tzinfo=timezone.utc),
    )
    assert [a.code for a in svc.compute_alerts([entry], date(2026, 4, 1))[entry.id]] == ["late_submission"]
    entry.first_submitted_at = datetime(2026, 3, 5, tzinfo=timezone.utc)
    entry.submitted_at = datetime(2026, 3, 30, tzinfo=timezone.utc)
    assert svc.compute_alerts([entry], date(2026, 4, 1))[entry.id] == []


async def test_login_limit_is_per_account(client: AsyncClient, monkeypatch):
    monkeypatch.setattr(settings, "LOGIN_RATE_LIMIT", "2/minute")
    for _ in range(2):
        assert (await client.post("/api/auth/login", json={"username": "a", "password": "x"})).status_code == 401
    assert (await client.post("/api/auth/login", json={"username": "A", "password": "x"})).status_code == 429
    assert (await client.post("/api/auth/login", json={"username": "b", "password": "x"})).status_code == 401


async def test_pin_login_only_reaches_own_timesheets(client: AsyncClient, monkeypatch):
    monkeypatch.setattr(settings, "APP_BRAND", "aqua")
    ctx = await _setup(client)
    gm = ctx["gm"]
    line = await _submitted_line(client, ctx)
    boss = ctx["approver"]
    await _grade(client, gm, boss, "Audit Manager")
    account, office = await _account(client, gm, ctx["team"], boss, role="superadmin", location_ids=[],
                                     is_hr_reviewer=True, hr_can_review_own=True)
    saved = await client.patch(f"/api/staff-profiles/{boss['id']}", json={"employee_id": "boss"}, headers=_h(gm))
    assert saved.status_code == 200
    pin = (await client.post(f"/api/staff-profiles/{boss['id']}/shift-pin", headers=_h(gm))).json()["pin"]
    monkeypatch.setattr(settings, "APP_BRAND", "cpa")
    login = (await client.post("/api/staff-shifts/login", json={"code": "boss", "pin": pin})).json()
    assert login["unit"]["has_timesheet_access"] is True
    token = login["access_token"]

    access = await _get(client, "access", token)
    assert [s["id"] for s in access["staff"]] == [boss["id"]]
    assert not (access["can_view_team"] or access["can_review_team"] or access["can_hr_review"])

    assert (await client.get("/api/job-lists", headers=_h(token))).status_code == 200
    assert [j["id"] for j in (await client.get("/api/jobs", headers=_h(token))).json()] == [ctx["job"]["id"]]
    mine = await _post(client, "mine", token, _chargeable(ctx, "2026-03-10"), 201)
    await _post(client, "mine/submit", token, WEEK)
    assert (await _get(client, "dashboard", token, **WEEK))["totals"]["line_count"] == 1
    other = await _get(client, "dashboard", token, staff_unit_id=ctx["staff"]["id"], **WEEK)
    assert other["totals"]["line_count"] == 1
    assert len(await _get(client, f"entries/{mine['id']}/history", token)) == 2

    await _get(client, "mine", token, 403, staff_unit_id=ctx["staff"]["id"], **WEEK)
    await _get(client, f"entries/{line['id']}/history", token, 404)
    for path in ("review", "report", "report/export", "directory", "hr/weeks"):
        await _get(client, path, token, 401, **WEEK)
    await _post(client, "review/approve", token, {"ids": [line["id"]]}, 401)
    assert (await client.get("/api/users", headers=_h(token))).status_code == 401
    assert (await client.delete(f"/api/jobs/{ctx['job']['id']}", headers=_h(token))).status_code == 401

    # The office account keeps its role, and a leftover staff cookie is ignored.
    me = (await client.get("/api/auth/me", headers=_h(office))).json()
    assert me["role"] == "superadmin" and me["is_hr_reviewer"]
    client.cookies.clear()
    client.cookies.set("staff_shift_access", token)
    assert (await client.get("/api/timesheets/access")).status_code == 401

    await client.patch(f"/api/users/{account['id']}", json={"is_active": False}, headers=_h(gm))
    office_login = await client.post("/api/auth/login", json={"username": account["username"], "password": "secret1"})
    assert office_login.status_code == 403
    pin_login = await client.post("/api/staff-shifts/login", json={"code": "boss", "pin": pin})
    assert pin_login.status_code == 200, pin_login.text
    assert pin_login.json()["unit"]["has_timesheet_access"] is True
    await _get(client, "access", pin_login.json()["access_token"])


async def test_role_and_grade_filters(client: AsyncClient):
    ctx = await _setup(client)
    gm, token = ctx["gm"], ctx["token"]
    await _grade(client, gm, ctx["staff"], "Audit Senior")
    charged = await _post(client, "mine", token, _chargeable(ctx, "2026-03-10"), 201)
    activity = next(iter(ctx["activities"].values()))
    other = await _post(client, "mine", token, {
        "work_date": "2026-03-11", "category_id": activity["parent_id"], "activity_id": activity["id"],
        "normal_hours": 2,
    }, 201)
    await _post(client, "mine/submit", token, WEEK)
    grade, role, na = charged["audit_grade_id"], charged["role_id"], ctx["roles"]["na"]["id"]

    async def found(**params):
        result = await _get(client, "report", gm, scope="all", **WEEK, **params)
        assert result["summary"]["line_count"] == len(result["entries"])
        board = await _get(client, "dashboard", gm, **WEEK, **params)
        assert board["totals"]["line_count"] == len(result["entries"])
        return {e["id"] for e in result["entries"]}

    assert await found(role_id=role) == {charged["id"]}
    assert await found(role_id=na) == {other["id"]}
    assert await found(audit_grade_id=grade) == {charged["id"], other["id"]}
    assert await found(audit_grade_id=str(uuid.uuid4())) == set()

    export = await client.get("/api/timesheets/report/export", params={**WEEK, "role_id": role}, headers=_h(gm))
    assert len(list(load_workbook(BytesIO(export.content)).active.iter_rows())) == 2

    weeks = (await _get(client, "hr/weeks", gm, audit_grade_id=grade, **WEEK))["weeks"]
    assert [w["staff"]["id"] for w in weeks] == [ctx["staff"]["id"]]

    units = await client.get("/api/units", params={"unit_type": "staff", "audit_grade_id": grade}, headers=_h(gm))
    assert [u["id"] for u in units.json()] == [ctx["staff"]["id"]]

    hr_user, _ = await _account(client, gm, ctx["team"], is_hr_reviewer=True)
    users = await client.get("/api/users", params={"is_hr_reviewer": True}, headers=_h(gm))
    assert [u["id"] for u in users.json()] == [hr_user["id"]]


def _this_week() -> tuple[str, dict[str, str]]:
    today = attendance_today()
    monday = today - timedelta(days=today.weekday())
    return today.isoformat(), {
        "date_from": monday.isoformat(),
        "date_to": (monday + timedelta(days=6)).isoformat(),
    }


async def test_compliance_pass_needs_approval_and_hr(client: AsyncClient):
    work_date, week = _this_week()
    ctx = await _setup(client, report_date=(attendance_today() + timedelta(days=90)).isoformat())
    line = await _post(client, "mine", ctx["token"], _chargeable(ctx, work_date), 201)
    await _post(client, "mine/submit", ctx["token"], week)

    async def export_label() -> str:
        export = await client.get("/api/timesheets/report/export", params=week, headers=_h(ctx["gm"]))
        assert export.status_code == 200
        rows = list(load_workbook(BytesIO(export.content)).active.iter_rows(values_only=True))
        return rows[1][-1]

    assert await export_label() == "Pending"
    await _post(client, "review/approve", ctx["gm"], {"ids": [line["id"]]})
    assert await export_label() == "Pending"
    await _post(client, "hr/review", ctx["gm"], {"ids": [line["id"]], "decision": "verified"})
    assert await export_label() == "Pass"


async def test_superadmin_can_delete_a_report_line(client: AsyncClient):
    work_date, week = _this_week()
    ctx = await _setup(client, report_date=(attendance_today() + timedelta(days=90)).isoformat())
    line = await _post(client, "mine", ctx["token"], _chargeable(ctx, work_date), 201)
    await _post(client, "mine/submit", ctx["token"], week)
    _, admin = await _account(client, ctx["gm"], ctx["team"], role="admin")

    denied = await client.delete(f"/api/timesheets/report/{line['id']}", headers=_h(admin))
    assert denied.status_code == 403

    deleted = await client.delete(f"/api/timesheets/report/{line['id']}", headers=_h(ctx["gm"]))
    assert deleted.status_code == 204

    report = await _get(client, "report", ctx["gm"], scope="all", **week)
    assert report["entries"] == []
    history = await _get(client, "history", ctx["gm"], staff_unit_id=ctx["staff"]["id"], **week)
    assert history[0]["action"] == "deleted"
