import io
import uuid

import pytest
from httpx import AsyncClient
from openpyxl import Workbook

from app.config import settings
from tests.conftest import _insert_test_user


def _xlsx(rows: list[list[object]]) -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["DRJ Limited (Recovery)"])
    sheet.append(["Customer List"])
    sheet.append(["2026-11-30"])
    sheet.append(
        [
            "Customer ID",
            "Customer Name",
            "Contact",
            "Telephone 1",
            "Bill To Address 1",
            "Bill To Address 2",
            "Type",
            "Balance",
        ]
    )
    for row in rows:
        sheet.append(row)
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def _files(payload: bytes) -> dict:
    return {
        "file": (
            "customers.xlsx",
            payload,
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
    }


async def _superadmin_token(client: AsyncClient) -> str:
    username = f"gm_{uuid.uuid4().hex[:8]}"
    await _insert_test_user(username=username, email=f"{username}@test.com", role="superadmin")
    resp = await client.post("/api/auth/login", json={"username": username, "password": "admin123"})
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


async def _location(client: AsyncClient, token: str, name: str) -> dict:
    resp = await client.post(
        "/api/locations",
        json={"name_en": name, "name_zh": name, "code": name},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


@pytest.mark.asyncio
async def test_client_import_hidden_unless_cpa(
    client: AsyncClient, admin_token: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "APP_BRAND", "aqua")
    resp = await client.post(
        "/api/units/client-import/preview",
        files=_files(_xlsx([])),
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_client_import_requires_drj_locations(
    client: AsyncClient, admin_token: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "APP_BRAND", "cpa")
    resp = await client.post(
        "/api/units/client-import/preview",
        files=_files(_xlsx([["AD09", "Alfa Concept Investments Limited", "", "", "", "", "", 0]])),
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 422
    assert "DRJ" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_client_import_preview_and_commit(
    client: AsyncClient, sample_location: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "APP_BRAND", "cpa")
    admin_token = await _superadmin_token(client)
    await _location(client, admin_token, "DRJ")
    await _location(client, admin_token, "DRJA")

    existing_code = f"KEEP-{uuid.uuid4().hex[:6]}"
    created = await client.post(
        "/api/units",
        json={
            "code": existing_code,
            "full_name": "Old Name",
            "unit_type": "student",
            "registered_location_id": sample_location["id"],
            "scan_location_ids": [sample_location["id"]],
            "remarks": "keep me",
            "phone": "11112222",
        },
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert created.status_code == 201, created.text

    staff_code = f"STF-{uuid.uuid4().hex[:6]}"
    staff = await client.post(
        "/api/units",
        json={
            "code": staff_code,
            "full_name": "A Staff Member",
            "unit_type": "staff",
            "registered_location_id": sample_location["id"],
            "scan_location_ids": [sample_location["id"]],
        },
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert staff.status_code == 201, staff.text

    cut_name = "Asian American Global Manufacturing Lim"
    assert len(cut_name) == 39
    complete_long = "Access Star Telecom (Hong Kong) Limited"
    assert len(complete_long) == 39

    payload = _xlsx(
        [
            ["AD09", "Alfa Concept Investments Limited", "Paul", "28542988", "17/F Champion Building,", "287 Des Voeux Road,", "", 1500],
            [existing_code, "Updated Client Limited", " ", "", "New Street 1", "", "", 0],
            ["AD127", cut_name, "", "", "", "", "", 0],
            ["AS001", complete_long, "", "", "", "", "", 0],
            ["Macmetal (HongKong)", "Macmetal (HongKong) New Energy Technolo", "", "", "", "", "", 0],
            ["VL01", "Vaslink Enterprises Limited", "Wendy", "2.35E+22", "", "", "", 0],
            ["AD09", "Duplicate Should Skip", "", "", "", "", "", 0],
            [staff_code, "Should Not Replace Staff", "", "", "", "", "", 0],
            ["", "", "", "", "", "", "", None],
        ]
    )
    headers = {"Authorization": f"Bearer {admin_token}"}

    preview = await client.post("/api/units/client-import/preview", files=_files(payload), headers=headers)
    assert preview.status_code == 200, preview.text
    body = preview.json()
    assert body["committed"] is False
    assert body["created"] == 5
    assert body["updated"] == 1
    assert body["skipped"] == 2

    def marked(code: str, message: str, will_import: bool) -> bool:
        return any(
            issue["code"] == code and issue["message"] == message and issue["will_import"] is will_import
            for issue in body["issues"]
        )

    assert marked("AD127", "Name looks cut off at 39 characters", True)
    assert marked("Macmetal (HongKong)", "Customer ID is not a normal code", True)
    assert marked("Macmetal (HongKong)", "Name looks cut off at 39 characters", True)
    assert marked("VL01", "Telephone was stored as scientific notation", True)
    assert marked("AD09", "Duplicate customer ID in this file", False)
    assert marked(staff_code, "This code belongs to a staff record and was not imported", False)
    assert not any(issue["code"] == "AS001" and issue["message"].startswith("Name looks cut off") for issue in body["issues"])

    committed = await client.post("/api/units/client-import", files=_files(payload), headers=headers)
    assert committed.status_code == 200, committed.text
    assert committed.json()["committed"] is True
    assert committed.json()["created"] == 5

    listed = await client.get("/api/units", params={"search": "AD09", "page_size": 50}, headers=headers)
    assert listed.status_code == 200
    ad09 = next(item for item in listed.json() if item["code"] == "AD09")
    assert ad09["full_name"] == "Alfa Concept Investments Limited"
    assert ad09["phone"] == "28542988"
    assert ad09["address"] == "17/F Champion Building, 287 Des Voeux Road,"
    assert ad09["remarks"] == "Paul"
    assert ad09["unit_type"] == "student"
    assert {loc["name_en"] for loc in ad09["scan_locations"]} == {"DRJA", "DRJ"}
    assert ad09["registered_location"]["name_en"] == "DRJ"

    kept = await client.get("/api/units", params={"search": existing_code, "page_size": 20}, headers=headers)
    updated = next(item for item in kept.json() if item["code"] == existing_code)
    assert updated["full_name"] == "Updated Client Limited"
    assert updated["phone"] is None
    assert updated["address"] == "New Street 1"
    assert updated["remarks"] == "keep me"
    assert updated["registered_location_id"] == sample_location["id"]

    staff_after = await client.get("/api/units", params={"search": staff_code, "page_size": 20}, headers=headers)
    staff_row = next(item for item in staff_after.json() if item["code"] == staff_code)
    assert staff_row["unit_type"] == "staff"
    assert staff_row["full_name"] == "A Staff Member"

    odd = await client.get("/api/units", params={"search": "VL01", "page_size": 20}, headers=headers)
    vl01 = next(item for item in odd.json() if item["code"] == "VL01")
    assert vl01["phone"] == "2.35E+22"
    mac = await client.get("/api/units", params={"search": "Macmetal", "page_size": 20}, headers=headers)
    assert any(item["code"] == "Macmetal (HongKong)" for item in mac.json())
