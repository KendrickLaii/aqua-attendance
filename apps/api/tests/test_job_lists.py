import uuid

import pytest
from httpx import AsyncClient

from app.config import settings
from tests.conftest import _insert_test_user


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


async def _office_token(client: AsyncClient) -> str:
    uname = f"office_{uuid.uuid4().hex[:8]}"
    await _insert_test_user(username=uname, email=f"{uname}@test.com", role="user", full_name="Office")
    resp = await client.post("/api/auth/login", json={"username": uname, "password": "admin123"})
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


async def _items(client: AsyncClient, token: str, list_key: str, **params) -> list[dict]:
    resp = await client.get("/api/job-lists", params={"list_key": list_key, **params}, headers=_auth(token))
    assert resp.status_code == 200, resp.text
    return resp.json()


async def test_lists_seed_defaults(client: AsyncClient, admin_token: str):
    categories = await _items(client, admin_token, "category")
    chargeable = {c["system_key"] for c in categories if c["is_chargeable"]}
    assert {"chargeable_audit", "chargeable_advisory"} <= chargeable

    activities = await _items(client, admin_token, "activity")
    by_code = {a["code"]: a for a in activities}
    leave = next(c for c in categories if c["system_key"] == "leave")
    assert by_code["LV-OTL"]["parent_id"] == leave["id"]
    assert "NC-CPD" in by_code

    roles = await _items(client, admin_token, "role")
    assert {"ep", "eqr"} <= {r["system_key"] for r in roles}


async def test_office_user_reads_but_cannot_edit(client: AsyncClient):
    token = await _office_token(client)
    assert await _items(client, token, "grade")
    resp = await client.post(
        "/api/job-lists", json={"list_key": "grade", "label": "Nope"}, headers=_auth(token)
    )
    assert resp.status_code == 403


async def test_create_rename_and_delete_custom_item(client: AsyncClient, admin_token: str):
    label = f"Remote {uuid.uuid4().hex[:6]}"
    resp = await client.post(
        "/api/job-lists", json={"list_key": "location", "label": f"  {label} "}, headers=_auth(admin_token)
    )
    assert resp.status_code == 201, resp.text
    item = resp.json()
    assert item["label"] == label
    assert item["system_key"] is None

    dup = await client.post(
        "/api/job-lists", json={"list_key": "location", "label": label.upper()}, headers=_auth(admin_token)
    )
    assert dup.status_code == 409

    resp = await client.patch(
        f"/api/job-lists/{item['id']}", json={"is_active": False}, headers=_auth(admin_token)
    )
    assert resp.status_code == 200
    active = await _items(client, admin_token, "location")
    assert item["id"] not in {i["id"] for i in active}
    everything = await _items(client, admin_token, "location", include_inactive=True)
    assert item["id"] in {i["id"] for i in everything}

    resp = await client.delete(f"/api/job-lists/{item['id']}", headers=_auth(admin_token))
    assert resp.status_code == 204


async def test_activity_needs_code_and_category(client: AsyncClient, admin_token: str):
    categories = await _items(client, admin_token, "category")
    cpd = next(c for c in categories if c["system_key"] == "nc_cpd")
    grade = (await _items(client, admin_token, "grade"))[0]
    label = f"Seminar {uuid.uuid4().hex[:6]}"

    no_code = await client.post(
        "/api/job-lists",
        json={"list_key": "activity", "label": label, "parent_id": cpd["id"]},
        headers=_auth(admin_token),
    )
    assert no_code.status_code == 422

    bad_parent = await client.post(
        "/api/job-lists",
        json={"list_key": "activity", "label": label, "code": "nc-sem", "parent_id": grade["id"]},
        headers=_auth(admin_token),
    )
    assert bad_parent.status_code == 422

    code = f"NC-{uuid.uuid4().hex[:4]}".upper()
    resp = await client.post(
        "/api/job-lists",
        json={"list_key": "activity", "label": label, "code": code.lower(), "parent_id": cpd["id"]},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 201, resp.text
    assert resp.json()["code"] == code

    dup_code = await client.post(
        "/api/job-lists",
        json={"list_key": "activity", "label": label + " 2", "code": code, "parent_id": cpd["id"]},
        headers=_auth(admin_token),
    )
    assert dup_code.status_code == 409

    in_use = await client.delete(f"/api/job-lists/{cpd['id']}", headers=_auth(admin_token))
    assert in_use.status_code == 409


async def test_built_in_items_rename_only(client: AsyncClient, admin_token: str):
    categories = await _items(client, admin_token, "category")
    audit = next(c for c in categories if c["system_key"] == "chargeable_audit")

    for body in ({"is_active": False}, {"is_chargeable": False}):
        resp = await client.patch(f"/api/job-lists/{audit['id']}", json=body, headers=_auth(admin_token))
        assert resp.status_code == 409, body
    resp = await client.delete(f"/api/job-lists/{audit['id']}", headers=_auth(admin_token))
    assert resp.status_code == 409

    new_label = f"Audit & Assurance {uuid.uuid4().hex[:4]}"
    resp = await client.patch(
        f"/api/job-lists/{audit['id']}", json={"label": new_label, "sort_order": 0}, headers=_auth(admin_token)
    )
    assert resp.status_code == 200
    assert resp.json()["label"] == new_label
    assert resp.json()["system_key"] == "chargeable_audit"


async def test_job_lists_404_when_disabled(
    client: AsyncClient, admin_token: str, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(settings, "JOB_MANAGEMENT_ENABLED", False)
    resp = await client.get("/api/job-lists", headers=_auth(admin_token))
    assert resp.status_code == 404
