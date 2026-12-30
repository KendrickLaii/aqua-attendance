from httpx import AsyncClient

from tests.test_jobs import _h, _login
from tests.test_timesheets import _chargeable, _list, _login_as_staff, _setup


async def _submitted_line(client: AsyncClient, ctx: dict, work_date: str = "2026-03-09") -> dict:
    line = await client.post("/api/timesheets/mine", json=_chargeable(ctx, work_date), headers=_h(ctx["token"]))
    assert line.status_code == 201, line.text
    resp = await client.post(
        "/api/timesheets/mine/submit", json={"date_from": work_date, "date_to": work_date}, headers=_h(ctx["token"])
    )
    assert resp.status_code == 200, resp.text
    return resp.json()[0]


async def test_manager_approves_and_queries(client: AsyncClient):
    ctx = await _setup(client)
    manager_token = await _login_as_staff(client, ctx["gm"], ctx["team"], ctx["manager"])
    first = await _submitted_line(client, ctx, "2026-03-09")
    second = await _submitted_line(client, ctx, "2026-03-10")

    queue = await client.get("/api/timesheets/review", headers=_h(manager_token))
    assert queue.status_code == 200
    assert {first["id"], second["id"]} <= {row["id"] for row in queue.json()}

    partner_token = await _login_as_staff(client, ctx["gm"], ctx["team"], ctx["partner"])
    assert first["id"] not in {row["id"] for row in (await client.get("/api/timesheets/review", headers=_h(partner_token))).json()}
    not_mine = await client.post("/api/timesheets/review/approve", json={"ids": [first["id"]]}, headers=_h(partner_token))
    assert not_mine.status_code == 403

    approved = await client.post("/api/timesheets/review/approve", json={"ids": [first["id"]]}, headers=_h(manager_token))
    assert approved.status_code == 200, approved.text
    assert approved.json()[0]["status"] == "approved"

    no_note = await client.post("/api/timesheets/review/query", json={"ids": [second["id"]]}, headers=_h(manager_token))
    assert no_note.status_code == 422
    queried = await client.post(
        "/api/timesheets/review/query",
        json={"ids": [second["id"]], "note": "Add the WP reference"},
        headers=_h(manager_token),
    )
    assert queried.json()[0]["status"] == "queried"

    twice = await client.post("/api/timesheets/review/approve", json={"ids": [first["id"]]}, headers=_h(manager_token))
    assert twice.status_code == 409

    edited = await client.patch(
        f"/api/timesheets/mine/{second['id']}",
        json=_chargeable(ctx, "2026-03-10", description="Revenue testing WP C3.1"),
        headers=_h(ctx["token"]),
    )
    assert edited.status_code == 200, edited.text
    resubmitted = await client.post(
        "/api/timesheets/mine/submit", json={"date_from": "2026-03-10", "date_to": "2026-03-10"}, headers=_h(ctx["token"])
    )
    assert resubmitted.json()[0]["status"] == "submitted"
    assert resubmitted.json()[0]["review_note"] is None


async def test_admin_queue_and_hr_status(client: AsyncClient):
    ctx = await _setup(client)
    line = await _submitted_line(client, ctx)
    gm = ctx["gm"]

    staff_queue = await client.get("/api/timesheets/review", params={"scope": "all"}, headers=_h(ctx["token"]))
    assert staff_queue.status_code == 403

    queue = await client.get("/api/timesheets/review", params={"scope": "all"}, headers=_h(gm))
    assert line["id"] in {row["id"] for row in queue.json()}

    statuses = await _list(client, gm, "hr_status")
    verify = {"ids": [line["id"]], "decision": "verified"}
    early = await client.post("/api/timesheets/hr/review", json=verify, headers=_h(gm))
    assert early.status_code == 409

    approved = await client.post("/api/timesheets/review/approve", json={"ids": [line["id"]]}, headers=_h(gm))
    assert approved.status_code == 200

    resp = await client.post("/api/timesheets/hr/review", json=verify, headers=_h(gm))
    assert resp.status_code == 200, resp.text
    assert resp.json()[0]["hr_status_id"] == statuses["verified"]["id"]

    other_admin = await _login(client, "admin")
    blocked = await client.get("/api/timesheets/review", params={"scope": "all", "status": "approved"}, headers=_h(other_admin))
    assert line["id"] not in {row["id"] for row in blocked.json()}


async def test_cannot_approve_own_lines(client: AsyncClient):
    ctx = await _setup(client)
    line = await _submitted_line(client, ctx)
    resp = await client.post("/api/timesheets/review/approve", json={"ids": [line["id"]]}, headers=_h(ctx["token"]))
    assert resp.status_code == 403
