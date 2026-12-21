import uuid

import pytest
from httpx import AsyncClient

from tests.conftest import scan_body


@pytest.mark.asyncio
async def test_list_units_x_total_count(
    client: AsyncClient, admin_token: str, sample_location: dict
) -> None:
    for i in range(3):
        code = f"CNT-{uuid.uuid4().hex[:6]}"
        resp = await client.post(
            "/api/units",
            json={
                "code": code,
                "full_name": f"Unit {i}",
                "unit_type": "student",
                "registered_location_id": sample_location["id"],
                "scan_location_ids": [sample_location["id"]],
            },
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert resp.status_code == 201

    resp = await client.get(
        "/api/units",
        params={"page": 1, "page_size": 2},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 200
    assert resp.headers.get("X-Total-Count") == "3"
    assert len(resp.json()) == 2


@pytest.mark.asyncio
async def test_list_units_attendance_status_filter(
    client: AsyncClient,
    admin_token: str,
    sample_unit: dict,
):
    qr = await client.get(
        f"/api/qr/token/{sample_unit['id']}",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    token = qr.json()["qr_token"]

    scan = await client.post(
        "/api/attendance/scan",
        json=scan_body(token, sample_unit, event_type="check_in"),
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert scan.status_code == 200
    assert scan.json()["attendance_status"] == "checked_in"

    checked_in = await client.get(
        "/api/units",
        params={"attendance_status": "checked_in"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert checked_in.status_code == 200
    assert checked_in.headers.get("X-Total-Count") == "1"
    assert len(checked_in.json()) == 1
    assert checked_in.json()[0]["id"] == sample_unit["id"]

    checked_out = await client.get(
        "/api/units",
        params={"attendance_status": "checked_out"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert checked_out.status_code == 200
    assert checked_out.headers.get("X-Total-Count") == "0"
    assert checked_out.json() == []


@pytest.mark.asyncio
async def test_list_units_invalid_attendance_status(client: AsyncClient, admin_token: str) -> None:
    resp = await client.get(
        "/api/units",
        params={"attendance_status": "invalid"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_staff_profile_employment_type(
    client: AsyncClient, admin_token: str, sample_location: dict
) -> None:
    headers = {"Authorization": f"Bearer {admin_token}"}
    code = f"EMP-{uuid.uuid4().hex[:6]}"

    # 1. Create staff unit (employment_type moved to staff_profiles)
    create = await client.post(
        "/api/units",
        json={
            "code": code,
            "full_name": "Part-time Tutor",
            "unit_type": "staff",
            "registered_location_id": sample_location["id"],
            "scan_location_ids": [sample_location["id"]],
        },
        headers=headers,
    )
    assert create.status_code == 201
    unit_id = create.json()["id"]

    # 2. Create staff_profile with employment_type
    profile = await client.post(
        f"/api/staff-profiles/{unit_id}",
        json={
            "employment_type": "part_time",
            "department": "Math",
        },
        headers=headers,
    )
    assert profile.status_code == 201
    assert profile.json()["employment_type"] == "part_time"

    # 3. Verify staff_profile has employment_type
    get_profile = await client.get(
        f"/api/staff-profiles/{unit_id}",
        headers=headers,
    )
    assert get_profile.status_code == 200
    assert get_profile.json()["employment_type"] == "part_time"

    # 4. Update employment_type
    updated = await client.patch(
        f"/api/staff-profiles/{unit_id}",
        json={"employment_type": "full_time"},
        headers=headers,
    )
    assert updated.status_code == 200
    assert updated.json()["employment_type"] == "full_time"


@pytest.mark.asyncio
async def test_unit_requires_registered_and_scan_locations(
    client: AsyncClient, admin_token: str
) -> None:
    headers = {"Authorization": f"Bearer {admin_token}"}
    resp = await client.post(
        "/api/units",
        json={
            "code": f"NOLOC-{uuid.uuid4().hex[:6]}",
            "full_name": "Missing locations",
            "unit_type": "student",
        },
        headers=headers,
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_unit_registered_and_scan_locations(
    client: AsyncClient,
    admin_token: str,
    sample_location: dict,
    sample_location_b: dict,
) -> None:
    headers = {"Authorization": f"Bearer {admin_token}"}
    code = f"LOC-{uuid.uuid4().hex[:6]}"

    create = await client.post(
        "/api/units",
        json={
            "code": code,
            "full_name": "Multi-branch staff",
            "unit_type": "staff",
            "registered_location_id": sample_location["id"],
            "scan_location_ids": [sample_location["id"], sample_location_b["id"]],
        },
        headers=headers,
    )
    assert create.status_code == 201
    body = create.json()
    assert body["registered_location_id"] == sample_location["id"]
    assert body["registered_location"]["name_en"] == sample_location["name_en"]
    assert set(body["scan_location_ids"]) == {sample_location["id"], sample_location_b["id"]}
    assert len(body["scan_locations"]) == 2

    patch = await client.patch(
        f"/api/units/{body['id']}",
        json={
            "scan_location_ids": [sample_location_b["id"]],
            "registered_location_id": sample_location_b["id"],
        },
        headers=headers,
    )
    assert patch.status_code == 200
    updated = patch.json()
    assert updated["registered_location_id"] == sample_location_b["id"]
    assert updated["scan_location_ids"] == [sample_location_b["id"]]


async def _create_staff(
    client: AsyncClient,
    token: str,
    location_id: str,
    *,
    employment_type: str,
) -> dict:
    resp = await client.post(
        "/api/units",
        json={
            "code": f"EMP-{uuid.uuid4().hex[:6]}",
            "full_name": f"{employment_type} staff",
            "unit_type": "staff",
            "registered_location_id": location_id,
            "scan_location_ids": [location_id],
            "staff_profile": {"employment_type": employment_type},
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


@pytest.mark.asyncio
async def test_list_units_employment_type_filter(
    client: AsyncClient, admin_token: str, sample_location: dict
) -> None:
    headers = {"Authorization": f"Bearer {admin_token}"}
    part = await _create_staff(client, admin_token, sample_location["id"], employment_type="part_time")
    await _create_staff(client, admin_token, sample_location["id"], employment_type="full_time")

    resp = await client.get(
        "/api/units",
        params={"unit_type": "staff", "employment_type": "part_time", "page_size": 50},
        headers=headers,
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert resp.headers.get("X-Total-Count") == "1"
    assert [row["id"] for row in body] == [part["id"]]
    assert body[0]["staff_profile"]["employment_type"] == "part_time"


@pytest.mark.asyncio
async def test_list_units_registered_location_filter(
    client: AsyncClient,
    admin_token: str,
    sample_location: dict,
    sample_location_b: dict,
) -> None:
    headers = {"Authorization": f"Bearer {admin_token}"}
    here = await client.post(
        "/api/units",
        json={
            "code": f"LOC-{uuid.uuid4().hex[:6]}",
            "full_name": "At branch A",
            "unit_type": "student",
            "registered_location_id": sample_location["id"],
            "scan_location_ids": [sample_location["id"]],
        },
        headers=headers,
    )
    assert here.status_code == 201, here.text
    other = await client.post(
        "/api/units",
        json={
            "code": f"LOC-{uuid.uuid4().hex[:6]}",
            "full_name": "At branch B",
            "unit_type": "student",
            "registered_location_id": sample_location_b["id"],
            "scan_location_ids": [sample_location_b["id"]],
        },
        headers=headers,
    )
    assert other.status_code == 201, other.text

    resp = await client.get(
        "/api/units",
        params={"registered_location_id": sample_location["id"], "page_size": 50},
        headers=headers,
    )
    assert resp.status_code == 200, resp.text
    ids = {row["id"] for row in resp.json()}
    assert here.json()["id"] in ids
    assert other.json()["id"] not in ids


@pytest.mark.asyncio
async def test_list_units_scan_location_filter(
    client: AsyncClient,
    admin_token: str,
    sample_location: dict,
    sample_location_b: dict,
) -> None:
    headers = {"Authorization": f"Bearer {admin_token}"}
    home = await client.post(
        "/api/units",
        json={
            "code": f"SCN-{uuid.uuid4().hex[:6]}",
            "full_name": "Registered at A, scans at B",
            "unit_type": "student",
            "registered_location_id": sample_location["id"],
            "scan_location_ids": [sample_location["id"], sample_location_b["id"]],
        },
        headers=headers,
    )
    assert home.status_code == 201, home.text
    only_b = await client.post(
        "/api/units",
        json={
            "code": f"SCN-{uuid.uuid4().hex[:6]}",
            "full_name": "Only branch B",
            "unit_type": "student",
            "registered_location_id": sample_location_b["id"],
            "scan_location_ids": [sample_location_b["id"]],
        },
        headers=headers,
    )
    assert only_b.status_code == 201, only_b.text

    scan_b = await client.get(
        "/api/units",
        params={"scan_location_id": sample_location_b["id"], "page_size": 50},
        headers=headers,
    )
    assert scan_b.status_code == 200, scan_b.text
    scan_ids = {row["id"] for row in scan_b.json()}
    assert home.json()["id"] in scan_ids
    assert only_b.json()["id"] in scan_ids

    registered_b = await client.get(
        "/api/units",
        params={"registered_location_id": sample_location_b["id"], "page_size": 50},
        headers=headers,
    )
    assert registered_b.status_code == 200, registered_b.text
    registered_ids = {row["id"] for row in registered_b.json()}
    assert home.json()["id"] not in registered_ids
    assert only_b.json()["id"] in registered_ids
