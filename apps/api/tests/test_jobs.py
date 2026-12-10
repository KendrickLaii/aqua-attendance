import uuid

from httpx import AsyncClient

from tests.conftest import _insert_test_user


async def _login(client: AsyncClient, role: str) -> str:
    uname = f"{role}_{uuid.uuid4().hex[:8]}"
    await _insert_test_user(username=uname, email=f"{uname}@test.com", role=role)
    resp = await client.post("/api/auth/login", json={"username": uname, "password": "admin123"})
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def _h(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


async def _team(client: AsyncClient, gm: str, name: str) -> str:
    resp = await client.post("/api/locations", json={"name_en": name}, headers=_h(gm))
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


async def _unit(client: AsyncClient, gm: str, team: str, unit_type: str, name: str = "Person") -> dict:
    body = {
        "code": f"U-{uuid.uuid4().hex[:6]}",
        "full_name": name,
        "unit_type": unit_type,
        "registered_location_id": team,
        "scan_location_ids": [team],
    }
    if unit_type == "staff":
        body["staff_profile"] = {"employment_type": "full_time"}
    resp = await client.post("/api/units", json=body, headers=_h(gm))
    assert resp.status_code == 201, resp.text
    return resp.json()


async def test_create_job_with_people_and_archive_deadline(client: AsyncClient):
    gm = await _login(client, "superadmin")
    team = await _team(client, gm, "Audit A")
    client_unit = await _unit(client, gm, team, "student", "Jicheng Leasing")
    partner = await _unit(client, gm, team, "staff", "Raymond Chan")
    manager = await _unit(client, gm, team, "staff", "Kenneth Ho")

    resp = await client.post(
        "/api/jobs",
        json={
            "location_id": team,
            "client_id": client_unit["id"],
            "code": " JY103-AA23 ",
            "engagement": "Annual Audit 2023",
            "year_end": "31-Dec",
            "partner_id": partner["id"],
            "manager_id": manager["id"],
            "budget_hours": 360,
            "report_date": "2024-04-15",
        },
        headers=_h(gm),
    )
    assert resp.status_code == 201, resp.text
    job = resp.json()
    assert job["code"] == "JY103-AA23"
    assert job["client"]["full_name"] == "Jicheng Leasing"
    assert job["partner"]["full_name"] == "Raymond Chan"
    assert job["eqr"] is None
    assert job["archive_deadline"] == "2024-06-14"
    assert job["entity_category"] == "non_pie"

    dup = await client.post(
        "/api/jobs",
        json={"location_id": team, "client_id": client_unit["id"], "code": "jy103-aa23", "engagement": "Again"},
        headers=_h(gm),
    )
    assert dup.status_code == 409

    found = await client.get("/api/jobs", params={"search": "jicheng"}, headers=_h(gm))
    assert job["id"] in {row["id"] for row in found.json()}

    closed = await client.patch(f"/api/jobs/{job['id']}", json={"status": "closed", "report_date": None}, headers=_h(gm))
    assert closed.status_code == 200, closed.text
    assert closed.json()["status"] == "closed"
    assert closed.json()["archive_deadline"] is None

    blocked = await client.delete(f"/api/units/{client_unit['id']}", headers=_h(gm))
    assert blocked.status_code == 409

    deleted = await client.delete(f"/api/jobs/{job['id']}", headers=_h(gm))
    assert deleted.status_code == 204


async def test_job_refs_must_be_client_and_staff(client: AsyncClient):
    gm = await _login(client, "superadmin")
    team = await _team(client, gm, "Audit Refs")
    client_unit = await _unit(client, gm, team, "student")
    staff = await _unit(client, gm, team, "staff")
    base = {"location_id": team, "code": f"J-{uuid.uuid4().hex[:5]}", "engagement": "Audit"}

    not_client = await client.post("/api/jobs", json={**base, "client_id": staff["id"]}, headers=_h(gm))
    assert not_client.status_code == 422
    not_staff = await client.post(
        "/api/jobs", json={**base, "client_id": client_unit["id"], "eqr_id": client_unit["id"]}, headers=_h(gm)
    )
    assert not_staff.status_code == 422


async def test_jobs_are_scoped_by_team(client: AsyncClient):
    gm = await _login(client, "superadmin")
    manager = await _login(client, "admin")
    mine = await _team(client, gm, "Jobs Mine")
    other = await _team(client, gm, "Jobs Other")
    manager_id = (await client.get("/api/auth/me", headers=_h(manager))).json()["id"]
    assert (await client.patch(f"/api/users/{manager_id}", json={"location_ids": [mine]}, headers=_h(gm))).status_code == 200

    client_unit = await _unit(client, gm, mine, "student")

    async def job_in(team: str) -> str:
        resp = await client.post(
            "/api/jobs",
            json={"location_id": team, "client_id": client_unit["id"], "code": f"J-{uuid.uuid4().hex[:5]}", "engagement": "Audit"},
            headers=_h(gm),
        )
        assert resp.status_code == 201, resp.text
        return resp.json()["id"]

    mine_job = await job_in(mine)
    other_job = await job_in(other)

    visible = await client.get("/api/jobs", headers=_h(manager))
    ids = {row["id"] for row in visible.json()}
    assert mine_job in ids
    assert other_job not in ids
    assert (await client.get(f"/api/jobs/{other_job}", headers=_h(manager))).status_code == 403
    moved = await client.patch(f"/api/jobs/{mine_job}", json={"location_id": other}, headers=_h(manager))
    assert moved.status_code == 403

    office = await _login(client, "user")
    office_id = (await client.get("/api/auth/me", headers=_h(office))).json()["id"]
    await client.patch(f"/api/users/{office_id}", json={"location_ids": [mine]}, headers=_h(gm))
    assert (await client.get("/api/jobs", headers=_h(office))).status_code == 200
    write = await client.patch(f"/api/jobs/{mine_job}", json={"engagement": "x"}, headers=_h(office))
    assert write.status_code == 403
