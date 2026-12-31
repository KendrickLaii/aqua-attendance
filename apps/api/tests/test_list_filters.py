import uuid

import pytest
from httpx import AsyncClient

from app.attendance_tz import attendance_today
from tests.test_jobs import _h, _login, _team, _unit
from tests.test_timesheet_review import _submitted_line
from tests.test_timesheets import _setup


@pytest.mark.asyncio
async def test_users_search_email_office_login_and_team(
    client: AsyncClient, sample_location: dict, sample_location_b: dict
) -> None:
    gm = await _login(client, "superadmin")
    username = f"filter_{uuid.uuid4().hex[:8]}"
    email = f"{username}@example.com"
    created = await client.post(
        "/api/users",
        json={
            "username": username,
            "email": email,
            "password": "admin123",
            "full_name": "Filter Person",
            "role": "user",
            "location_ids": [sample_location["id"]],
        },
        headers=_h(gm),
    )
    assert created.status_code == 201, created.text
    user_id = created.json()["id"]

    by_email = await client.get("/api/users", params={"search": email}, headers=_h(gm))
    assert by_email.status_code == 200
    assert any(row["id"] == user_id for row in by_email.json())

    await client.patch(f"/api/users/{user_id}", json={"is_active": False}, headers=_h(gm))
    off = await client.get("/api/users", params={"is_active": False, "search": username}, headers=_h(gm))
    assert off.status_code == 200
    assert [row["id"] for row in off.json()] == [user_id]

    team = await client.get(
        "/api/users",
        params={"location_id": sample_location["id"], "search": username},
        headers=_h(gm),
    )
    assert team.status_code == 200
    assert any(row["id"] == user_id for row in team.json())

    other = await client.get(
        "/api/users",
        params={"location_id": sample_location_b["id"], "search": username},
        headers=_h(gm),
    )
    assert other.status_code == 200
    assert other.json() == []


@pytest.mark.asyncio
async def test_units_employee_id_search_and_staff_status(
    client: AsyncClient, admin_token: str, sample_location: dict
) -> None:
    employee_id = f"E{uuid.uuid4().hex[:6]}"
    created = await client.post(
        "/api/units",
        json={
            "code": f"ST-{uuid.uuid4().hex[:6]}",
            "full_name": "Filter Staff",
            "unit_type": "staff",
            "registered_location_id": sample_location["id"],
            "scan_location_ids": [sample_location["id"]],
            "staff_profile": {"employment_type": "full_time", "employee_id": employee_id},
        },
        headers=_h(admin_token),
    )
    assert created.status_code == 201, created.text
    staff_id = created.json()["id"]

    found = await client.get("/api/units", params={"search": employee_id, "unit_type": "staff"}, headers=_h(admin_token))
    assert found.status_code == 200
    assert any(row["id"] == staff_id for row in found.json())

    missing = await client.get(
        "/api/units",
        params={"unit_type": "staff", "staff_status": "missing_employee_id"},
        headers=_h(admin_token),
    )
    assert missing.status_code == 200
    assert staff_id not in {row["id"] for row in missing.json()}

    no_login = await client.get(
        "/api/units",
        params={"unit_type": "staff", "staff_status": "no_login", "search": employee_id},
        headers=_h(admin_token),
    )
    assert no_login.status_code == 200
    assert any(row["id"] == staff_id for row in no_login.json())


@pytest.mark.asyncio
async def test_units_entity_category_filter(
    client: AsyncClient, admin_token: str, sample_location: dict
) -> None:
    created = await client.post(
        "/api/units",
        json={
            "code": f"CL-{uuid.uuid4().hex[:6]}",
            "full_name": "Listed Client",
            "unit_type": "student",
            "registered_location_id": sample_location["id"],
            "scan_location_ids": [sample_location["id"]],
            "student_profile": {"entity_category": "pie"},
        },
        headers=_h(admin_token),
    )
    assert created.status_code == 201, created.text
    client_id = created.json()["id"]

    pie = await client.get(
        "/api/units",
        params={"unit_type": "student", "entity_category": "pie", "search": "Listed Client"},
        headers=_h(admin_token),
    )
    assert pie.status_code == 200
    assert any(row["id"] == client_id for row in pie.json())

    non_pie = await client.get(
        "/api/units",
        params={"unit_type": "student", "entity_category": "non_pie", "search": "Listed Client"},
        headers=_h(admin_token),
    )
    assert non_pie.status_code == 200
    assert client_id not in {row["id"] for row in non_pie.json()}


@pytest.mark.asyncio
async def test_jobs_client_and_category_filters(client: AsyncClient) -> None:
    gm = await _login(client, "superadmin")
    team = await _team(client, gm, "Filter Team")
    client_unit = await _unit(client, gm, team, "student", "Filter Client")
    created = await client.post(
        "/api/jobs",
        json={
            "location_id": team,
            "client_id": client_unit["id"],
            "code": f"JB-{uuid.uuid4().hex[:6]}",
            "engagement": "Filter job",
            "entity_category": "pie",
        },
        headers=_h(gm),
    )
    assert created.status_code == 201, created.text
    job_id = created.json()["id"]

    by_client = await client.get("/api/jobs", params={"client_id": client_unit["id"]}, headers=_h(gm))
    assert by_client.status_code == 200
    assert any(row["id"] == job_id for row in by_client.json())

    pie = await client.get("/api/jobs", params={"entity_category": "pie", "client_id": client_unit["id"]}, headers=_h(gm))
    assert pie.status_code == 200
    assert any(row["id"] == job_id for row in pie.json())

    non_pie = await client.get(
        "/api/jobs",
        params={"entity_category": "non_pie", "client_id": client_unit["id"]},
        headers=_h(gm),
    )
    assert non_pie.status_code == 200
    assert job_id not in {row["id"] for row in non_pie.json()}


@pytest.mark.asyncio
async def test_audit_logs_search_across_pages(client: AsyncClient) -> None:
    gm = await _login(client, "superadmin")
    marker = f"audit-search-{uuid.uuid4().hex[:8]}"
    team = await client.post("/api/locations", json={"name_en": marker}, headers=_h(gm))
    assert team.status_code == 201, team.text

    found = await client.get("/api/audit-logs", params={"search": marker, "page_size": 10}, headers=_h(gm))
    assert found.status_code == 200
    assert any(marker in (row.get("description") or "") or marker in str(row.get("new_values")) for row in found.json())


@pytest.mark.asyncio
async def test_timesheet_report_team_and_compliance_filters(client: AsyncClient) -> None:
    ctx = await _setup(client, report_date=None)
    line = await _submitted_line(client, ctx, attendance_today().isoformat())
    gm = ctx["gm"]

    by_team = await client.get(
        "/api/timesheets/report",
        params={"scope": "all", "status": "submitted", "location_id": ctx["team"]},
        headers=_h(gm),
    )
    assert by_team.status_code == 200, by_team.text
    assert any(row["id"] == line["id"] for row in by_team.json()["entries"])

    pending = await client.get(
        "/api/timesheets/report",
        params={"scope": "all", "status": "any", "compliance": "pending", "staff_unit_id": ctx["staff"]["id"]},
        headers=_h(gm),
    )
    assert pending.status_code == 200, pending.text
    assert any(row["id"] == line["id"] for row in pending.json()["entries"])

    passed = await client.get(
        "/api/timesheets/report",
        params={"scope": "all", "status": "any", "compliance": "pass", "staff_unit_id": ctx["staff"]["id"]},
        headers=_h(gm),
    )
    assert passed.status_code == 200, passed.text
    assert line["id"] not in {row["id"] for row in passed.json()["entries"]}
