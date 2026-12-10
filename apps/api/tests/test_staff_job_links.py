import uuid

from httpx import AsyncClient


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


async def _staff(client: AsyncClient, token: str, location: dict, **profile) -> dict:
    resp = await client.post(
        "/api/units",
        json={
            "code": f"STF-{uuid.uuid4().hex[:6]}",
            "full_name": "Audit Staff",
            "unit_type": "staff",
            "registered_location_id": location["id"],
            "scan_location_ids": [location["id"]],
            "staff_profile": {"employment_type": "full_time", **profile},
        },
        headers=_auth(token),
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


async def _grade(client: AsyncClient, token: str) -> dict:
    resp = await client.get("/api/job-lists", params={"list_key": "grade"}, headers=_auth(token))
    return resp.json()[0]


async def test_staff_profile_saves_grade_and_approver(
    client: AsyncClient, admin_token: str, sample_location: dict
):
    grade = await _grade(client, admin_token)
    partner = await _staff(client, admin_token, sample_location)
    staff = await _staff(
        client, admin_token, sample_location, audit_grade_id=grade["id"], default_approver_id=partner["id"]
    )
    resp = await client.get(f"/api/staff-profiles/{staff['id']}", headers=_auth(admin_token))
    assert resp.json()["audit_grade_id"] == grade["id"]
    assert resp.json()["default_approver_id"] == partner["id"]


async def test_staff_profile_rejects_bad_grade_and_self_approver(
    client: AsyncClient, admin_token: str, sample_location: dict, sample_unit: dict
):
    staff = await _staff(client, admin_token, sample_location)
    role = (await client.get("/api/job-lists", params={"list_key": "role"}, headers=_auth(admin_token))).json()[0]

    for body in (
        {"audit_grade_id": role["id"]},
        {"default_approver_id": staff["id"]},
        {"default_approver_id": sample_unit["id"]},
    ):
        resp = await client.patch(f"/api/staff-profiles/{staff['id']}", json=body, headers=_auth(admin_token))
        assert resp.status_code == 422, body


async def test_user_links_to_one_staff(client: AsyncClient, admin_token: str, sample_location: dict, sample_unit: dict):
    staff = await _staff(client, admin_token, sample_location)

    def user_body(**extra) -> dict:
        name = f"u_{uuid.uuid4().hex[:8]}"
        return {"username": name, "email": f"{name}@test.com", "password": "secret1", "role": "user",
                "location_ids": [sample_location["id"]], **extra}

    resp = await client.post("/api/users", json=user_body(staff_unit_id=staff["id"]), headers=_auth(admin_token))
    assert resp.status_code == 201, resp.text
    linked = resp.json()
    assert linked["staff_unit_id"] == staff["id"]

    taken = await client.post("/api/users", json=user_body(staff_unit_id=staff["id"]), headers=_auth(admin_token))
    assert taken.status_code == 409

    not_staff = await client.post(
        "/api/users", json=user_body(staff_unit_id=sample_unit["id"]), headers=_auth(admin_token)
    )
    assert not_staff.status_code == 422

    other = await client.post("/api/users", json=user_body(), headers=_auth(admin_token))
    assert other.json()["staff_unit_id"] is None
    resp = await client.patch(
        f"/api/users/{other.json()['id']}", json={"staff_unit_id": staff["id"]}, headers=_auth(admin_token)
    )
    assert resp.status_code == 409

    resp = await client.patch(f"/api/users/{linked['id']}", json={"staff_unit_id": None}, headers=_auth(admin_token))
    assert resp.status_code == 200
    assert resp.json()["staff_unit_id"] is None
    resp = await client.patch(
        f"/api/users/{other.json()['id']}", json={"staff_unit_id": staff["id"]}, headers=_auth(admin_token)
    )
    assert resp.json()["staff_unit_id"] == staff["id"]
