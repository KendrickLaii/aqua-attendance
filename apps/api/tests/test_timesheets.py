import uuid

from httpx import AsyncClient

from tests.test_jobs import _h, _login, _team, _unit


async def _list(client: AsyncClient, token: str, list_key: str) -> dict[str, dict]:
    rows = (await client.get("/api/job-lists", params={"list_key": list_key}, headers=_h(token))).json()
    return {row["code"] or row["system_key"] or row["label"]: row for row in rows}


async def _login_as_staff(client: AsyncClient, gm: str, team: str, staff: dict) -> str:
    name = f"ts_{uuid.uuid4().hex[:8]}"
    created = await client.post(
        "/api/users",
        json={
            "username": name,
            "email": f"{name}@test.com",
            "password": "secret1",
            "role": "user",
            "location_ids": [team],
            "staff_unit_id": staff["id"],
        },
        headers=_h(gm),
    )
    assert created.status_code == 201, created.text
    resp = await client.post("/api/auth/login", json={"username": name, "password": "secret1"})
    return resp.json()["access_token"]


async def _setup(client: AsyncClient, report_date: str | None = "2026-03-31") -> dict:
    gm = await _login(client, "superadmin")
    team = await _team(client, gm, f"TS {uuid.uuid4().hex[:4]}")
    client_unit = await _unit(client, gm, team, "student", "Client Co")
    partner = await _unit(client, gm, team, "staff", "Partner")
    manager = await _unit(client, gm, team, "staff", "Manager")
    approver = await _unit(client, gm, team, "staff", "Default Approver")
    staff = await _unit(client, gm, team, "staff", "Junior")
    await client.patch(
        f"/api/staff-profiles/{staff['id']}", json={"default_approver_id": approver["id"]}, headers=_h(gm)
    )
    job = await client.post(
        "/api/jobs",
        json={
            "location_id": team,
            "client_id": client_unit["id"],
            "code": f"J-{uuid.uuid4().hex[:5]}",
            "engagement": "Annual Audit 2025",
            "partner_id": partner["id"],
            "manager_id": manager["id"],
            "report_date": report_date,
        },
        headers=_h(gm),
    )
    assert job.status_code == 201, job.text
    token = await _login_as_staff(client, gm, team, staff)
    return {
        "gm": gm,
        "team": team,
        "token": token,
        "staff": staff,
        "job": job.json(),
        "partner": partner,
        "manager": manager,
        "approver": approver,
        "categories": await _list(client, gm, "category"),
        "activities": await _list(client, gm, "activity"),
        "roles": await _list(client, gm, "role"),
        "phases": await _list(client, gm, "phase"),
    }


def _chargeable(ctx: dict, work_date: str, **extra) -> dict:
    return {
        "work_date": work_date,
        "category_id": ctx["categories"]["chargeable_audit"]["id"],
        "job_id": ctx["job"]["id"],
        "role_id": ctx["roles"]["assistant"]["id"],
        "phase_id": ctx["phases"]["phase_3"]["id"],
        "normal_hours": 6,
        "description": "Revenue testing WP C3",
        **extra,
    }


async def test_login_without_staff_cannot_use_timesheet(client: AsyncClient):
    token = await _login(client, "admin")
    resp = await client.get(
        "/api/timesheets/mine", params={"date_from": "2026-03-02", "date_to": "2026-03-08"}, headers=_h(token)
    )
    assert resp.status_code == 409


async def test_chargeable_line_needs_job_role_phase_and_work(client: AsyncClient):
    ctx = await _setup(client)
    for missing in ("job_id", "role_id", "phase_id", "description"):
        body = _chargeable(ctx, "2026-03-02")
        body[missing] = None
        resp = await client.post("/api/timesheets/mine", json=body, headers=_h(ctx["token"]))
        assert resp.status_code == 422, missing

    na_role = _chargeable(ctx, "2026-03-02", role_id=ctx["roles"]["na"]["id"])
    assert (await client.post("/api/timesheets/mine", json=na_role, headers=_h(ctx["token"]))).status_code == 422
    no_hours = _chargeable(ctx, "2026-03-02", normal_hours=0)
    assert (await client.post("/api/timesheets/mine", json=no_hours, headers=_h(ctx["token"]))).status_code == 422

    ok = await client.post("/api/timesheets/mine", json=_chargeable(ctx, "2026-03-02"), headers=_h(ctx["token"]))
    assert ok.status_code == 201, ok.text
    line = ok.json()
    assert line["is_chargeable"] is True
    assert line["status"] == "draft"
    assert line["job"]["code"] == ctx["job"]["code"]


async def test_non_chargeable_line_needs_matching_activity(client: AsyncClient):
    ctx = await _setup(client)
    leave = ctx["categories"]["leave"]["id"]
    body = {"work_date": "2026-03-03", "category_id": leave, "normal_hours": 8}
    assert (await client.post("/api/timesheets/mine", json=body, headers=_h(ctx["token"]))).status_code == 422

    wrong = {**body, "activity_id": ctx["activities"]["NC-CPD"]["id"]}
    assert (await client.post("/api/timesheets/mine", json=wrong, headers=_h(ctx["token"]))).status_code == 422

    right = {**body, "activity_id": ctx["activities"]["LV-AL"]["id"], "job_id": ctx["job"]["id"]}
    resp = await client.post("/api/timesheets/mine", json=right, headers=_h(ctx["token"]))
    assert resp.status_code == 201, resp.text
    assert resp.json()["job_id"] is None
    assert resp.json()["activity"]["code"] == "LV-AL"


async def test_alerts_listed_together(client: AsyncClient):
    ctx = await _setup(client, report_date="2026-01-31")
    # After the report date (not phase 6) and after the 60-day archive deadline (2026-04-01).
    late = _chargeable(ctx, "2026-04-06", normal_hours=7)
    first = await client.post("/api/timesheets/mine", json=late, headers=_h(ctx["token"]))
    assert first.status_code == 201, first.text
    codes = {a["code"] for a in first.json()["alerts"]}
    assert {"after_archive", "post_report_phase", "late_submission"} <= codes

    second = await client.post(
        "/api/timesheets/mine", json=_chargeable(ctx, "2026-04-06", normal_hours=2), headers=_h(ctx["token"])
    )
    assert "over_standard_day" in {a["code"] for a in second.json()["alerts"]}

    week = await client.get(
        "/api/timesheets/mine", params={"date_from": "2026-04-06", "date_to": "2026-04-12"}, headers=_h(ctx["token"])
    )
    assert week.status_code == 200
    assert len(week.json()["entries"]) == 2
    assert all("over_standard_day" in {a["code"] for a in e["alerts"]} for e in week.json()["entries"])
    assert week.json()["staff"]["default_approver"] == "Default Approver"


async def test_submit_locks_lines_and_picks_approver(client: AsyncClient):
    ctx = await _setup(client)
    token = ctx["token"]
    for who in ("manager", "partner", "approver"):
        await _login_as_staff(client, ctx["gm"], ctx["team"], ctx[who])
    assistant = (await client.post("/api/timesheets/mine", json=_chargeable(ctx, "2026-03-09"), headers=_h(token))).json()
    as_manager = (await client.post(
        "/api/timesheets/mine",
        json=_chargeable(ctx, "2026-03-10", role_id=ctx["roles"]["manager"]["id"]),
        headers=_h(token),
    )).json()
    cpd = (await client.post(
        "/api/timesheets/mine",
        json={
            "work_date": "2026-03-11",
            "category_id": ctx["categories"]["nc_cpd"]["id"],
            "activity_id": ctx["activities"]["NC-CPD"]["id"],
            "normal_hours": 3,
        },
        headers=_h(token),
    )).json()

    resp = await client.post(
        "/api/timesheets/mine/submit", json={"date_from": "2026-03-09", "date_to": "2026-03-15"}, headers=_h(token)
    )
    assert resp.status_code == 200, resp.text
    approvers = {row["id"]: row["approver_unit_id"] for row in resp.json()}
    assert approvers[assistant["id"]] == ctx["manager"]["id"]
    assert approvers[as_manager["id"]] == ctx["partner"]["id"]
    assert approvers[cpd["id"]] == ctx["approver"]["id"]
    assert all(row["status"] == "submitted" for row in resp.json())

    locked = await client.patch(
        f"/api/timesheets/mine/{assistant['id']}", json=_chargeable(ctx, "2026-03-09"), headers=_h(token)
    )
    assert locked.status_code == 409
    assert (await client.delete(f"/api/timesheets/mine/{assistant['id']}", headers=_h(token))).status_code == 409

    again = await client.post(
        "/api/timesheets/mine/submit", json={"date_from": "2026-03-09", "date_to": "2026-03-15"}, headers=_h(token)
    )
    assert again.status_code == 422

    blocked = await client.delete(f"/api/jobs/{ctx['job']['id']}", headers=_h(ctx["gm"]))
    assert blocked.status_code == 409


async def _grade(client: AsyncClient, gm: str, staff: dict, label: str) -> None:
    grades = (await client.get("/api/job-lists", params={"list_key": "grade"}, headers=_h(gm))).json()
    grade_id = next(row["id"] for row in grades if row["label"] == label)
    resp = await client.patch(f"/api/staff-profiles/{staff['id']}", json={"audit_grade_id": grade_id}, headers=_h(gm))
    assert resp.status_code == 200, resp.text


async def test_header_comes_from_staff_record(client: AsyncClient):
    ctx = await _setup(client)
    await _grade(client, ctx["gm"], ctx["staff"], "Audit Senior")
    week = await client.get(
        "/api/timesheets/mine", params={"date_from": "2026-03-02", "date_to": "2026-03-08"}, headers=_h(ctx["token"])
    )
    assert week.json()["staff"]["audit_grade"] == "Audit Senior"
    assert week.json()["staff"]["code"] == ctx["staff"]["code"]

    access = (await client.get("/api/timesheets/access", headers=_h(ctx["token"]))).json()
    assert access["can_view_team"] is False
    assert [row["id"] for row in access["staff"]] == [ctx["staff"]["id"]]

    removed = await client.patch(
        "/api/timesheets/mine/profile", json={"full_name": "X", "code": "X"}, headers=_h(ctx["token"])
    )
    assert removed.status_code >= 400


async def test_manager_grade_fills_in_for_team(client: AsyncClient):
    ctx = await _setup(client)
    await _grade(client, ctx["gm"], ctx["manager"], "Audit Manager")
    manager_token = await _login_as_staff(client, ctx["gm"], ctx["team"], ctx["manager"])
    on_behalf = {"staff_unit_id": ctx["staff"]["id"]}

    access = (await client.get("/api/timesheets/access", headers=_h(manager_token))).json()
    assert access["can_view_team"] is True
    assert access["can_review_team"] is False
    assert {ctx["staff"]["id"], ctx["manager"]["id"]} <= {row["id"] for row in access["staff"]}

    line = await client.post(
        "/api/timesheets/mine", params=on_behalf, json=_chargeable(ctx, "2026-03-09"), headers=_h(manager_token)
    )
    assert line.status_code == 201, line.text
    assert line.json()["staff_unit_id"] == ctx["staff"]["id"]
    assert line.json()["entered_by"]["username"].startswith("ts_")

    submitted = await client.post(
        "/api/timesheets/mine/submit",
        params=on_behalf,
        json={"date_from": "2026-03-09", "date_to": "2026-03-09"},
        headers=_h(manager_token),
    )
    assert submitted.status_code == 200, submitted.text

    report = await client.get(
        "/api/timesheets/review", params={"scope": "all", "status": "any"}, headers=_h(manager_token)
    )
    assert report.status_code == 200
    assert line.json()["id"] in {row["id"] for row in report.json()}

    other = await _setup(client)
    blocked = await client.get(
        "/api/timesheets/mine",
        params={"date_from": "2026-03-02", "date_to": "2026-03-08", "staff_unit_id": other["staff"]["id"]},
        headers=_h(manager_token),
    )
    assert blocked.status_code == 403

    junior = await client.get(
        "/api/timesheets/mine",
        params={"date_from": "2026-03-02", "date_to": "2026-03-08", "staff_unit_id": ctx["manager"]["id"]},
        headers=_h(ctx["token"]),
    )
    assert junior.status_code == 403
    assert (await client.get("/api/timesheets/review", params={"scope": "all"}, headers=_h(ctx["token"]))).status_code == 403


async def test_cannot_touch_other_staff_lines(client: AsyncClient):
    ctx = await _setup(client)
    other = await _setup(client)
    line = (await client.post("/api/timesheets/mine", json=_chargeable(ctx, "2026-03-02"), headers=_h(ctx["token"]))).json()
    resp = await client.delete(f"/api/timesheets/mine/{line['id']}", headers=_h(other["token"]))
    assert resp.status_code == 404
    foreign_job = _chargeable(ctx, "2026-03-02")
    resp = await client.post("/api/timesheets/mine", json=foreign_job, headers=_h(other["token"]))
    assert resp.status_code == 422
