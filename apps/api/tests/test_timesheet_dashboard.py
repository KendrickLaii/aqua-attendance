from httpx import AsyncClient

from tests.test_jobs import _h, _login
from tests.test_timesheets import _chargeable, _setup

PERIOD = {"date_from": "2026-03-01", "date_to": "2026-03-31"}


async def _add(client: AsyncClient, ctx: dict, body: dict) -> None:
    resp = await client.post("/api/timesheets/mine", json=body, headers=_h(ctx["token"]))
    assert resp.status_code == 201, resp.text


async def _submit(client: AsyncClient, ctx: dict) -> None:
    resp = await client.post("/api/timesheets/mine/submit", json=PERIOD, headers=_h(ctx["token"]))
    assert resp.status_code == 200, resp.text


async def test_dashboard_totals_staff_and_jobs(client: AsyncClient):
    ctx = await _setup(client)
    budget = await client.patch(f"/api/jobs/{ctx['job']['id']}", json={"budget_hours": 20}, headers=_h(ctx["gm"]))
    assert budget.status_code == 200, budget.text

    await _add(client, ctx, _chargeable(ctx, "2026-03-09", normal_hours=6, ot_hours=2))
    await _add(client, ctx, {
        "work_date": "2026-03-10",
        "category_id": ctx["categories"]["nc_cpd"]["id"],
        "activity_id": ctx["activities"]["NC-CPD"]["id"],
        "normal_hours": 3,
    })
    await _add(client, ctx, {
        "work_date": "2026-03-11",
        "category_id": ctx["categories"]["leave"]["id"],
        "activity_id": ctx["activities"]["LV-OTL"]["id"],
        "normal_hours": 1,
    })
    await _submit(client, ctx)
    await _add(client, ctx, _chargeable(ctx, "2026-03-12", normal_hours=4))

    resp = await client.get("/api/timesheets/dashboard", params=PERIOD, headers=_h(ctx["gm"]))
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["totals"]["total_hours"] == 12
    assert data["totals"]["chargeable_hours"] == 8
    assert data["totals"]["ot_hours"] == 2
    assert round(data["totals"]["utilisation"], 3) == round(8 / 12, 3)

    person = next(row for row in data["by_staff"] if row["staff"]["id"] == ctx["staff"]["id"])
    assert person["training_hours"] == 3
    assert person["otl_taken_hours"] == 1
    assert person["otl_balance_hours"] == 1

    job = data["by_job"][0]
    assert job["budget_hours"] == 20
    assert job["to_date_hours"] == 8
    assert job["remaining_hours"] == 12
    assert job["period_ot_hours"] == 2
    assert job["budget_used"] == 0.4
    assert job["phase_3_hours"] == 8
    assert job["phase_1_2_hours"] == 0

    categories = {row["label"]: row for row in data["by_category"]}
    audit = categories[ctx["categories"]["chargeable_audit"]["label"]]
    assert (audit["normal_hours"], audit["ot_hours"], audit["total_hours"], audit["entry_count"]) == (6, 2, 8, 1)
    assert round(audit["share"], 3) == round(8 / 12, 3)
    assert categories[ctx["categories"]["nc_admin"]["label"]]["total_hours"] == 0

    recon = data["reconciliation"]
    assert (recon["ot_hours"], recon["otl_hours"], recon["net_ot_hours"], recon["cpd_hours"]) == (2, 1, 1, 3)

    phases = {row["label"]: row for row in data["by_phase"]}
    assert phases[ctx["phases"]["phase_3"]["label"]]["non_pie_hours"] == 8
    assert phases[ctx["phases"]["phase_3"]["label"]]["share"] == 1
    assert ctx["phases"]["na"]["label"] not in phases
    roles = {row["label"]: row for row in data["by_role"]}
    assert roles[ctx["roles"]["assistant"]["label"]]["total_hours"] == 8
    assert data["leadership_ratio"] == 0

    with_drafts = await client.get(
        "/api/timesheets/dashboard", params={**PERIOD, "include_drafts": True}, headers=_h(ctx["gm"])
    )
    assert with_drafts.json()["totals"]["total_hours"] == 16
    assert with_drafts.json()["by_job"][0]["to_date_hours"] == 12


async def test_dashboard_scope(client: AsyncClient):
    ctx = await _setup(client)
    await _add(client, ctx, _chargeable(ctx, "2026-03-09"))
    await _submit(client, ctx)

    mine = await client.get("/api/timesheets/dashboard", params=PERIOD, headers=_h(ctx["token"]))
    assert mine.status_code == 200
    assert [row["staff"]["id"] for row in mine.json()["by_staff"]] == [ctx["staff"]["id"]]

    other_admin = await _login(client, "admin")
    other = await client.get("/api/timesheets/dashboard", params=PERIOD, headers=_h(other_admin))
    assert ctx["staff"]["id"] not in {row["staff"]["id"] for row in other.json()["by_staff"]}

    too_long = await client.get(
        "/api/timesheets/dashboard", params={"date_from": "2025-01-01", "date_to": "2026-03-31"}, headers=_h(ctx["gm"])
    )
    assert too_long.status_code == 422
