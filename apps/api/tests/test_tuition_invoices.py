import uuid
from datetime import date
from types import SimpleNamespace

import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.config import settings
from app.models.course_enrollment import EnrollmentPurchase
from app.services.tuition_invoice_generator import _BillingContext, _lines_from_enrollment
from tests.conftest import TestSessionLocal


def _ctx(**overrides) -> _BillingContext:
    kwargs = {
        "first_day": date.min,
        "last_day": date.max,
        "unbilled_line_ids": set(),
    }
    kwargs.update(overrides)
    return _BillingContext(**kwargs)


def _one_line(enrollment, ctx: _BillingContext | None = None):
    lines, _ = _lines_from_enrollment(enrollment, ctx or _ctx())
    return lines[0] if lines else None


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(autouse=True)
def _tuition_brand_is_aqua(monkeypatch: pytest.MonkeyPatch) -> None:
    """Generate tests describe the tuition-centre rule unless a test opts into CPA."""
    monkeypatch.setattr(settings, "APP_BRAND", "aqua")


async def _create_spu(client: AsyncClient, admin_token: str, location_id: str | None = None) -> dict:
    if location_id is None:
        loc = await client.post(
            "/api/locations",
            json={"name_en": f"Team {uuid.uuid4().hex[:4]}"},
            headers=_auth(admin_token),
        )
        assert loc.status_code == 201, loc.text
        location_id = loc.json()["id"]
    resp = await client.post(
        "/api/course-spus",
        json={
            "location_id": location_id,
            "code": f"ENG-{uuid.uuid4().hex[:6]}",
            "name_zh": "英文進修班",
            "subject": "english",
        },
        headers=_auth(admin_token),
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


async def _create_sku(client: AsyncClient, admin_token: str, spu_id: str, **overrides) -> dict:
    payload = {
        "spu_id": spu_id,
        "code": f"A1-{uuid.uuid4().hex[:6]}",
        "name_zh": "A1 英文進修班",
        "schedule_note": "Mon 17:30-19:00",
        "price": 800,
        "billing_unit": "monthly",
        **overrides,
    }
    resp = await client.post("/api/course-skus", json=payload, headers=_auth(admin_token))
    assert resp.status_code == 201, resp.text
    return resp.json()


async def _enroll(
    client: AsyncClient,
    admin_token: str,
    unit_id: str,
    sku_id: str,
    **overrides,
) -> dict:
    payload = {"unit_id": unit_id, "sku_id": sku_id, **overrides}
    resp = await client.post("/api/course-enrollments", json=payload, headers=_auth(admin_token))
    assert resp.status_code == 201, resp.text
    return resp.json()


@pytest.mark.asyncio
async def test_generate_monthly_invoice_from_enrollment(
    client: AsyncClient, admin_token: str, sample_unit: dict
) -> None:
    spu = await _create_spu(client, admin_token)
    sku = await _create_sku(client, admin_token, spu["id"])
    await _enroll(
        client,
        admin_token,
        sample_unit["id"],
        sku["id"],
        start_date="2026-06-01",
        end_date="2026-08-31",
    )

    resp = await client.post(
        "/api/tuition-invoices/generate?year=2026&month=6",
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200, resp.text
    result = resp.json()
    assert result["created"] == 1
    assert result["updated"] == 0
    assert result["skipped"] == 0

    listed = await client.get(
        "/api/tuition-invoices?year=2026&month=6",
        headers=_auth(admin_token),
    )
    assert listed.status_code == 200, listed.text
    invoices = listed.json()
    assert len(invoices) == 1
    invoice = invoices[0]
    assert invoice["unit_id"] == sample_unit["id"]
    assert invoice["status"] == "draft"
    assert float(invoice["total"]) == 800
    assert len(invoice["lines"]) == 1
    line = invoice["lines"][0]
    assert line["sku_code"] == sku["code"]
    assert line["billing_unit"] == "monthly"
    assert float(line["unit_price"]) == 800
    assert float(line["quantity"]) == 1
    assert float(line["amount"]) == 800


@pytest.mark.asyncio
async def test_list_invoices_without_year_month_returns_all_months(
    client: AsyncClient, admin_token: str, sample_unit: dict
) -> None:
    spu = await _create_spu(client, admin_token)
    sku = await _create_sku(client, admin_token, spu["id"])
    await _enroll(
        client,
        admin_token,
        sample_unit["id"],
        sku["id"],
        start_date="2026-06-01",
        end_date="2026-07-31",
    )
    await client.post(
        "/api/tuition-invoices/generate?year=2026&month=6",
        headers=_auth(admin_token),
    )
    await client.post(
        "/api/tuition-invoices/generate?year=2026&month=7",
        headers=_auth(admin_token),
    )

    june = await client.get("/api/tuition-invoices?year=2026&month=6", headers=_auth(admin_token))
    july = await client.get("/api/tuition-invoices?year=2026&month=7", headers=_auth(admin_token))
    all_listed = await client.get("/api/tuition-invoices", headers=_auth(admin_token))

    assert june.status_code == 200, june.text
    assert july.status_code == 200, july.text
    assert all_listed.status_code == 200, all_listed.text
    assert len(june.json()) == 1
    assert len(july.json()) == 1
    ids = {row["id"] for row in all_listed.json()}
    assert june.json()[0]["id"] in ids
    assert july.json()[0]["id"] in ids


@pytest.mark.asyncio
async def test_generate_skips_enrollment_outside_month(
    client: AsyncClient, admin_token: str, sample_unit: dict
) -> None:
    spu = await _create_spu(client, admin_token)
    sku = await _create_sku(client, admin_token, spu["id"])
    await _enroll(
        client,
        admin_token,
        sample_unit["id"],
        sku["id"],
        start_date="2026-07-01",
        end_date="2026-08-31",
    )

    resp = await client.post(
        "/api/tuition-invoices/generate?year=2026&month=6",
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["created"] == 0

    listed = await client.get(
        "/api/tuition-invoices?year=2026&month=6",
        headers=_auth(admin_token),
    )
    assert listed.json() == []


@pytest.mark.asyncio
async def test_generate_skips_cancelled_enrollment(
    client: AsyncClient, admin_token: str, sample_unit: dict
) -> None:
    spu = await _create_spu(client, admin_token)
    sku = await _create_sku(client, admin_token, spu["id"])
    enrollment = await _enroll(
        client,
        admin_token,
        sample_unit["id"],
        sku["id"],
        start_date="2026-06-01",
        end_date="2026-08-31",
    )
    cancel = await client.patch(
        f"/api/course-enrollments/{enrollment['id']}",
        json={"status": "cancelled"},
        headers=_auth(admin_token),
    )
    assert cancel.status_code == 200

    resp = await client.post(
        "/api/tuition-invoices/generate?year=2026&month=6",
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200
    assert resp.json()["created"] == 0


@pytest.mark.asyncio
async def test_generate_september_after_end_date_auto_leave(
    client: AsyncClient, admin_token: str, sample_unit: dict, monkeypatch
) -> None:
    from datetime import date

    from app.services import course_enrollment_expiry as course_enrollment_expiry

    monkeypatch.setattr(course_enrollment_expiry, "hong_kong_today", lambda: date(2026, 9, 15))
    spu = await _create_spu(client, admin_token)
    sku = await _create_sku(client, admin_token, spu["id"])
    enrollment = await _enroll(
        client,
        admin_token,
        sample_unit["id"],
        sku["id"],
        start_date="2026-09-01",
        end_date="2026-09-30",
    )
    assert enrollment["status"] == "active"

    monkeypatch.setattr(course_enrollment_expiry, "hong_kong_today", lambda: date(2026, 10, 2))
    listed = await client.get(
        f"/api/course-enrollments?sku_id={sku['id']}",
        headers=_auth(admin_token),
    )
    assert listed.status_code == 200
    assert listed.json()[0]["status"] == "completed"

    september = await client.post(
        "/api/tuition-invoices/generate?year=2026&month=9",
        headers=_auth(admin_token),
    )
    assert september.status_code == 200, september.text
    assert september.json()["created"] == 1

    october = await client.post(
        "/api/tuition-invoices/generate?year=2026&month=10",
        headers=_auth(admin_token),
    )
    assert october.status_code == 200, october.text
    assert october.json()["created"] == 0


def _purchase(quantity=8, price=150, billed_line_id=None, purchased_at=date(2026, 6, 1)):
    return SimpleNamespace(
        id=uuid.uuid4(),
        purchased_quantity=quantity,
        unit_price=price,
        purchased_at=purchased_at,
        billed_invoice_line_id=billed_line_id,
    )


def test_line_from_enrollment_per_session_bills_unbilled_purchase() -> None:
    sku = SimpleNamespace(id=uuid.uuid4(), code="SESS", name_zh="堂費班", price=150, billing_unit="per_session")
    enrollment = SimpleNamespace(id=uuid.uuid4(), sku=sku, unit_price=None, purchases=[_purchase()])
    line = _one_line(enrollment)
    assert line is not None
    assert line.billing_unit == "per_session"
    assert float(line.quantity) == 8
    assert float(line.amount) == 1200


def test_line_from_enrollment_per_session_skips_without_purchases() -> None:
    sku = SimpleNamespace(id=uuid.uuid4(), code="SESS", name_zh="堂費班", price=150, billing_unit="per_session")
    enrollment = SimpleNamespace(id=uuid.uuid4(), sku=sku, unit_price=None, purchases=[])
    assert _one_line(enrollment) is None


def test_line_from_enrollment_per_session_skips_billed_purchase() -> None:
    sku = SimpleNamespace(id=uuid.uuid4(), code="SESS", name_zh="堂費班", price=150, billing_unit="per_session")
    purchase = _purchase(billed_line_id=uuid.uuid4())
    enrollment = SimpleNamespace(id=uuid.uuid4(), sku=sku, unit_price=None, purchases=[purchase])
    assert _one_line(enrollment) is None

    # A line being rebuilt/voided this run does not block re-billing.
    line = _one_line(enrollment, _ctx(unbilled_line_ids={purchase.billed_invoice_line_id}))
    assert line is not None
    assert float(line.amount) == 1200


def test_line_from_enrollment_per_session_skips_future_purchase() -> None:
    sku = SimpleNamespace(id=uuid.uuid4(), code="SESS", name_zh="堂費班", price=150, billing_unit="per_session")
    purchase = _purchase(purchased_at=date(2026, 7, 1))
    enrollment = SimpleNamespace(id=uuid.uuid4(), sku=sku, unit_price=None, purchases=[purchase])
    assert _one_line(enrollment, _ctx(last_day=date(2026, 6, 30))) is None


def test_line_from_enrollment_per_session_skips_prior_month_purchase() -> None:
    sku = SimpleNamespace(id=uuid.uuid4(), code="SESS", name_zh="堂費班", price=150, billing_unit="per_session")
    purchase = _purchase(purchased_at=date(2026, 5, 20))
    enrollment = SimpleNamespace(id=uuid.uuid4(), sku=sku, unit_price=None, purchases=[purchase])
    assert _one_line(enrollment, _ctx(first_day=date(2026, 6, 1), last_day=date(2026, 6, 30))) is None


def test_line_from_enrollment_yearly_bills_only_in_start_month() -> None:
    sku = SimpleNamespace(id=uuid.uuid4(), code="YR", name_zh="年費", price=1200, billing_unit="yearly")
    enrollment = SimpleNamespace(
        id=uuid.uuid4(), sku=sku, unit_price=None, purchases=[], start_date=date(2024, 11, 3),
    )
    november = _ctx(first_day=date(2026, 11, 1), last_day=date(2026, 11, 30))
    june = _ctx(first_day=date(2026, 6, 1), last_day=date(2026, 6, 30))
    line = _one_line(enrollment, november)
    assert line is not None
    assert line.billing_unit == "yearly"
    assert float(line.amount) == 1200
    assert _one_line(enrollment, june) is None


def test_line_from_enrollment_yearly_without_start_bills_in_january() -> None:
    sku = SimpleNamespace(id=uuid.uuid4(), code="YR", name_zh="年費", price=900, billing_unit="yearly")
    enrollment = SimpleNamespace(
        id=uuid.uuid4(), sku=sku, unit_price=None, purchases=[], start_date=None,
    )
    january = _ctx(first_day=date(2026, 1, 1), last_day=date(2026, 1, 31))
    february = _ctx(first_day=date(2026, 2, 1), last_day=date(2026, 2, 28))
    assert _one_line(enrollment, january) is not None
    assert _one_line(enrollment, february) is None


def test_line_from_enrollment_monthly_ignores_purchased_quantity() -> None:
    sku = SimpleNamespace(id=uuid.uuid4(), code="MTH", name_zh="月費班", price=800, billing_unit="monthly")
    enrollment = SimpleNamespace(id=uuid.uuid4(), sku=sku, purchased_quantity=None, unit_price=None, purchases=[])
    line = _one_line(enrollment)
    assert line is not None
    assert float(line.quantity) == 1
    assert float(line.amount) == 800


@pytest.mark.asyncio
async def test_generate_per_session_bills_purchased_quantity_once(
    client: AsyncClient, admin_token: str, sample_unit: dict
) -> None:
    spu = await _create_spu(client, admin_token)
    sku = await _create_sku(client, admin_token, spu["id"], billing_unit="per_session", price=150)
    await _enroll(
        client,
        admin_token,
        sample_unit["id"],
        sku["id"],
        start_date="2026-06-01",
        end_date="2026-08-31",
        purchased_quantity=8,
    )

    first = await client.post(
        "/api/tuition-invoices/generate?year=2026&month=6",
        headers=_auth(admin_token),
    )
    assert first.json()["created"] == 1
    line = (
        await client.get("/api/tuition-invoices?year=2026&month=6", headers=_auth(admin_token))
    ).json()[0]["lines"][0]
    assert float(line["quantity"]) == 8
    assert float(line["amount"]) == 1200

    # Re-running Generate for the same month recomputes the same line (still draft).
    second = await client.post(
        "/api/tuition-invoices/generate?year=2026&month=6",
        headers=_auth(admin_token),
    )
    assert second.json()["updated"] == 1
    line_again = (
        await client.get("/api/tuition-invoices?year=2026&month=6", headers=_auth(admin_token))
    ).json()[0]["lines"][0]
    assert float(line_again["quantity"]) == 8

    # A later month does not bill the one-time charge again.
    july = await client.post(
        "/api/tuition-invoices/generate?year=2026&month=7",
        headers=_auth(admin_token),
    )
    assert july.status_code == 200, july.text
    july_listed = await client.get(
        "/api/tuition-invoices?year=2026&month=7",
        headers=_auth(admin_token),
    )
    assert july_listed.json() == []


@pytest.mark.asyncio
async def test_generate_per_session_skips_when_purchased_quantity_missing(
    client: AsyncClient, admin_token: str, sample_unit: dict
) -> None:
    """Enrolled while the SKU was monthly, then the SKU switched to per_session."""
    spu = await _create_spu(client, admin_token)
    sku = await _create_sku(client, admin_token, spu["id"], billing_unit="monthly", price=150)
    await _enroll(
        client,
        admin_token,
        sample_unit["id"],
        sku["id"],
        start_date="2026-06-01",
        end_date="2026-06-30",
    )
    switch = await client.patch(
        f"/api/course-skus/{sku['id']}",
        json={"billing_unit": "per_session"},
        headers=_auth(admin_token),
    )
    assert switch.status_code == 200, switch.text

    resp = await client.post(
        "/api/tuition-invoices/generate?year=2026&month=6",
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["created"] == 0
    listed = await client.get(
        "/api/tuition-invoices?year=2026&month=6",
        headers=_auth(admin_token),
    )
    assert listed.json() == []


@pytest.mark.asyncio
async def test_generate_per_session_rebills_after_invoice_voided(
    client: AsyncClient, admin_token: str, sample_unit: dict
) -> None:
    spu = await _create_spu(client, admin_token)
    sku = await _create_sku(client, admin_token, spu["id"], billing_unit="per_session", price=150)
    await _enroll(
        client,
        admin_token,
        sample_unit["id"],
        sku["id"],
        start_date="2026-06-01",
        end_date="2026-08-31",
        purchased_quantity=8,
    )

    await client.post(
        "/api/tuition-invoices/generate?year=2026&month=6",
        headers=_auth(admin_token),
    )
    invoice_id = (
        await client.get("/api/tuition-invoices?year=2026&month=6", headers=_auth(admin_token))
    ).json()[0]["id"]
    voided = await client.patch(
        f"/api/tuition-invoices/{invoice_id}",
        json={"status": "void"},
        headers=_auth(admin_token),
    )
    assert voided.status_code == 200, voided.text

    july = await client.post(
        "/api/tuition-invoices/generate?year=2026&month=7",
        headers=_auth(admin_token),
    )
    assert july.status_code == 200, july.text
    assert july.json()["created"] == 0
    assert july.json()["leftover_unbilled"] == 1

    june = await _generate(client, admin_token, 2026, 6)
    assert june["updated"] == 1
    june_line = (
        await client.get("/api/tuition-invoices?year=2026&month=6", headers=_auth(admin_token))
    ).json()[0]["lines"][0]
    assert float(june_line["quantity"]) == 8
    assert float(june_line["amount"]) == 1200


@pytest.mark.asyncio
async def test_generate_monthly_ignores_meeting_weekdays(
    client: AsyncClient, admin_token: str, sample_unit: dict
) -> None:
    spu = await _create_spu(client, admin_token)
    sku = await _create_sku(
        client,
        admin_token,
        spu["id"],
        billing_unit="monthly",
        price=800,
        meeting_weekdays=["monday", "tuesday", "wednesday", "thursday", "friday"],
    )
    await _enroll(
        client,
        admin_token,
        sample_unit["id"],
        sku["id"],
        start_date="2026-06-01",
        end_date="2026-06-30",
    )
    await client.post(
        "/api/tuition-invoices/generate?year=2026&month=6",
        headers=_auth(admin_token),
    )
    line = (
        await client.get("/api/tuition-invoices?year=2026&month=6", headers=_auth(admin_token))
    ).json()[0]["lines"][0]
    assert line["billing_unit"] == "monthly"
    assert float(line["quantity"]) == 1
    assert float(line["amount"]) == 800


@pytest.mark.asyncio
async def test_regenerate_updates_draft_and_skips_issued(
    client: AsyncClient, admin_token: str, sample_unit: dict
) -> None:
    spu = await _create_spu(client, admin_token)
    sku = await _create_sku(client, admin_token, spu["id"], price=800)
    await _enroll(
        client,
        admin_token,
        sample_unit["id"],
        sku["id"],
        start_date="2026-06-01",
        end_date="2026-08-31",
    )

    first = await client.post(
        "/api/tuition-invoices/generate?year=2026&month=6",
        headers=_auth(admin_token),
    )
    assert first.json()["created"] == 1

    listed = await client.get(
        "/api/tuition-invoices?year=2026&month=6",
        headers=_auth(admin_token),
    )
    invoice_id = listed.json()[0]["id"]

    second = await client.post(
        "/api/tuition-invoices/generate?year=2026&month=6",
        headers=_auth(admin_token),
    )
    assert second.json()["created"] == 0
    assert second.json()["updated"] == 1

    issued = await client.patch(
        f"/api/tuition-invoices/{invoice_id}",
        json={"status": "issued"},
        headers=_auth(admin_token),
    )
    assert issued.status_code == 200, issued.text
    assert issued.json()["status"] == "issued"

    third = await client.post(
        "/api/tuition-invoices/generate?year=2026&month=6",
        headers=_auth(admin_token),
    )
    assert third.json()["created"] == 0
    assert third.json()["skipped"] == 1
    assert third.json()["updated"] == 0

    listed = await client.get(
        "/api/tuition-invoices?year=2026&month=6",
        headers=_auth(admin_token),
    )
    assert len(listed.json()) == 1


@pytest.mark.asyncio
async def test_generate_deletes_stale_draft_after_cancel(
    client: AsyncClient, admin_token: str, sample_unit: dict
) -> None:
    spu = await _create_spu(client, admin_token)
    sku = await _create_sku(client, admin_token, spu["id"])
    enrollment = await _enroll(
        client,
        admin_token,
        sample_unit["id"],
        sku["id"],
        start_date="2026-06-01",
        end_date="2026-08-31",
    )

    first = await client.post(
        "/api/tuition-invoices/generate?year=2026&month=6",
        headers=_auth(admin_token),
    )
    assert first.json()["created"] == 1

    cancel = await client.patch(
        f"/api/course-enrollments/{enrollment['id']}",
        json={"status": "cancelled"},
        headers=_auth(admin_token),
    )
    assert cancel.status_code == 200

    second = await client.post(
        "/api/tuition-invoices/generate?year=2026&month=6",
        headers=_auth(admin_token),
    )
    assert second.status_code == 200, second.text
    assert second.json()["deleted"] == 1

    listed = await client.get(
        "/api/tuition-invoices?year=2026&month=6",
        headers=_auth(admin_token),
    )
    assert listed.json() == []


@pytest.mark.asyncio
async def test_issued_line_keeps_snapshot_after_sku_price_change(
    client: AsyncClient, admin_token: str, sample_unit: dict
) -> None:
    spu = await _create_spu(client, admin_token)
    sku = await _create_sku(client, admin_token, spu["id"], price=800)
    await _enroll(
        client,
        admin_token,
        sample_unit["id"],
        sku["id"],
        start_date="2026-06-01",
        end_date="2026-08-31",
    )
    await client.post(
        "/api/tuition-invoices/generate?year=2026&month=6",
        headers=_auth(admin_token),
    )
    listed = await client.get(
        "/api/tuition-invoices?year=2026&month=6",
        headers=_auth(admin_token),
    )
    invoice_id = listed.json()[0]["id"]
    issued = await client.patch(
        f"/api/tuition-invoices/{invoice_id}",
        json={"status": "issued"},
        headers=_auth(admin_token),
    )
    assert issued.status_code == 200

    price_change = await client.patch(
        f"/api/course-skus/{sku['id']}",
        json={"price": 999},
        headers=_auth(admin_token),
    )
    assert price_change.status_code == 200

    regen = await client.post(
        "/api/tuition-invoices/generate?year=2026&month=6",
        headers=_auth(admin_token),
    )
    assert regen.json()["skipped"] == 1

    after = await client.get(
        f"/api/tuition-invoices/{invoice_id}",
        headers=_auth(admin_token),
    )
    assert after.status_code == 200
    line = after.json()["lines"][0]
    assert float(line["unit_price"]) == 800
    assert float(after.json()["total"]) == 800


@pytest.mark.asyncio
async def test_paid_invoice_cannot_change_status(
    client: AsyncClient, admin_token: str, sample_unit: dict, sample_location: dict
) -> None:
    spu = await _create_spu(client, admin_token)
    sku = await _create_sku(client, admin_token, spu["id"])
    await _enroll(
        client,
        admin_token,
        sample_unit["id"],
        sku["id"],
        start_date="2026-06-01",
        end_date="2026-08-31",
    )
    await client.post(
        "/api/tuition-invoices/generate?year=2026&month=6",
        headers=_auth(admin_token),
    )
    invoice_id = (
        await client.get("/api/tuition-invoices?year=2026&month=6", headers=_auth(admin_token))
    ).json()[0]["id"]
    assert (
        await client.patch(
            f"/api/tuition-invoices/{invoice_id}",
            json={"status": "issued"},
            headers=_auth(admin_token),
        )
    ).status_code == 200
    paid = await client.patch(
        f"/api/tuition-invoices/{invoice_id}",
        json={"status": "paid"},
        headers=_auth(admin_token),
    )
    assert paid.status_code == 422

    created = await client.post(
        "/api/tuition-receipts",
        json={
            "location_id": sample_location["id"],
            "unit_id": sample_unit["id"],
            "paid_by": "Cash",
            "receipt_no": "1001",
            "receipt_date": "2026-09-02",
            "invoice_ids": [invoice_id],
        },
        headers=_auth(admin_token),
    )
    assert created.status_code == 201, created.text

    blocked = await client.patch(
        f"/api/tuition-invoices/{invoice_id}",
        json={"status": "void"},
        headers=_auth(admin_token),
    )
    assert blocked.status_code == 422
    fetched = await client.get(f"/api/tuition-invoices/{invoice_id}", headers=_auth(admin_token))
    assert fetched.json()["status"] == "paid"


@pytest.mark.asyncio
async def test_generate_skips_null_price_and_bills_completed_enrollment(
    client: AsyncClient, admin_token: str, sample_unit: dict
) -> None:
    spu = await _create_spu(client, admin_token)
    unpaid = await _create_sku(client, admin_token, spu["id"], price=None, code=f"NP-{uuid.uuid4().hex[:6]}")
    done = await _create_sku(client, admin_token, spu["id"], code=f"DN-{uuid.uuid4().hex[:6]}")
    await _enroll(
        client,
        admin_token,
        sample_unit["id"],
        unpaid["id"],
        start_date="2026-06-01",
        end_date="2026-06-30",
    )
    enrollment = await _enroll(
        client,
        admin_token,
        sample_unit["id"],
        done["id"],
        start_date="2026-06-01",
        end_date="2026-06-30",
    )
    complete = await client.patch(
        f"/api/course-enrollments/{enrollment['id']}",
        json={"status": "completed"},
        headers=_auth(admin_token),
    )
    assert complete.status_code == 200

    resp = await client.post(
        "/api/tuition-invoices/generate?year=2026&month=6",
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200
    assert resp.json()["created"] == 1
    listed = await client.get(
        "/api/tuition-invoices?year=2026&month=6",
        headers=_auth(admin_token),
    )
    invoices = listed.json()
    assert len(invoices) == 1
    assert len(invoices[0]["lines"]) == 1


@pytest.mark.asyncio
async def test_generate_merges_two_skus_onto_one_invoice(
    client: AsyncClient, admin_token: str, sample_unit: dict
) -> None:
    spu = await _create_spu(client, admin_token)
    sku_a = await _create_sku(client, admin_token, spu["id"], price=800, code=f"A-{uuid.uuid4().hex[:6]}")
    sku_b = await _create_sku(client, admin_token, spu["id"], price=150, code=f"B-{uuid.uuid4().hex[:6]}")
    await _enroll(
        client,
        admin_token,
        sample_unit["id"],
        sku_a["id"],
        start_date="2026-06-01",
        end_date="2026-06-30",
    )
    await _enroll(
        client,
        admin_token,
        sample_unit["id"],
        sku_b["id"],
        start_date="2026-06-01",
        end_date="2026-06-30",
    )

    resp = await client.post(
        "/api/tuition-invoices/generate?year=2026&month=6",
        headers=_auth(admin_token),
    )
    assert resp.json()["created"] == 1
    listed = await client.get(
        "/api/tuition-invoices?year=2026&month=6",
        headers=_auth(admin_token),
    )
    invoices = listed.json()
    assert len(invoices) == 1
    assert len(invoices[0]["lines"]) == 2
    assert float(invoices[0]["total"]) == 950


@pytest.mark.asyncio
async def test_generate_revives_void_when_enrollment_still_active(
    client: AsyncClient, admin_token: str, sample_unit: dict
) -> None:
    spu = await _create_spu(client, admin_token)
    sku = await _create_sku(client, admin_token, spu["id"])
    await _enroll(
        client,
        admin_token,
        sample_unit["id"],
        sku["id"],
        start_date="2026-06-01",
        end_date="2026-08-31",
    )
    await client.post(
        "/api/tuition-invoices/generate?year=2026&month=6",
        headers=_auth(admin_token),
    )
    invoice_id = (
        await client.get("/api/tuition-invoices?year=2026&month=6", headers=_auth(admin_token))
    ).json()[0]["id"]
    voided = await client.patch(
        f"/api/tuition-invoices/{invoice_id}",
        json={"status": "void"},
        headers=_auth(admin_token),
    )
    assert voided.status_code == 200
    patch_blocked = await client.patch(
        f"/api/tuition-invoices/{invoice_id}",
        json={"status": "draft"},
        headers=_auth(admin_token),
    )
    assert patch_blocked.status_code == 422

    regen = await client.post(
        "/api/tuition-invoices/generate?year=2026&month=6",
        headers=_auth(admin_token),
    )
    assert regen.status_code == 200
    assert regen.json()["updated"] == 1

    after = await client.get(
        f"/api/tuition-invoices/{invoice_id}",
        headers=_auth(admin_token),
    )
    assert after.json()["status"] == "draft"


async def _setup_supplement(client: AsyncClient, admin_token: str, sample_unit: dict) -> dict:
    """Monthly $800 billed and issued; per-session 3 × $190 bought in June."""
    spu = await _create_spu(client, admin_token)
    monthly = await _create_sku(client, admin_token, spu["id"], price=800)
    await _enroll(
        client,
        admin_token,
        sample_unit["id"],
        monthly["id"],
        start_date="2026-06-01",
        end_date="2026-08-31",
    )
    await _generate(client, admin_token, 2026, 6)
    issued = await client.patch(
        f"/api/tuition-invoices/{(await _june_invoices(client, admin_token))[0]['id']}",
        json={"status": "issued"},
        headers=_auth(admin_token),
    )
    assert issued.status_code == 200, issued.text

    per_session = await _create_sku(
        client, admin_token, spu["id"], billing_unit="per_session", price=190
    )
    enrollment = await _enroll(
        client,
        admin_token,
        sample_unit["id"],
        per_session["id"],
        start_date="2026-06-01",
        purchased_quantity=3,
    )
    return {"issued": issued.json(), "per_session_enrollment": enrollment}


@pytest.mark.asyncio
async def test_generate_creates_supplement_after_issue(
    client: AsyncClient, admin_token: str, sample_unit: dict
) -> None:
    setup = await _setup_supplement(client, admin_token, sample_unit)
    issued_invoice = setup["issued"]

    result = await _generate(client, admin_token, 2026, 6)
    assert result["created"] == 1
    assert result["updated"] == 0
    assert len(result["supplements"]) == 1
    supplement = result["supplements"][0]
    assert supplement["is_new"] is True
    assert supplement["unit_id"] == sample_unit["id"]
    assert supplement["prior_invoice_nos"] == [issued_invoice["invoice_no"]]
    assert len(supplement["lines"]) == 1
    assert float(supplement["lines"][0]["quantity"]) == 3
    assert float(supplement["lines"][0]["amount"]) == 570
    assert float(supplement["total"]) == 570

    invoices = await _june_invoices(client, admin_token)
    assert len(invoices) == 2
    first = next(inv for inv in invoices if inv["id"] == issued_invoice["id"])
    assert first["status"] == "issued"
    assert float(first["total"]) == 800
    assert len(first["lines"]) == 1
    draft = next(inv for inv in invoices if inv["id"] != issued_invoice["id"])
    assert draft["status"] == "draft"
    assert float(draft["total"]) == 570

    async with TestSessionLocal() as session:
        purchase = (
            await session.execute(
                select(EnrollmentPurchase).where(
                    EnrollmentPurchase.enrollment_id
                    == uuid.UUID(setup["per_session_enrollment"]["id"])
                )
            )
        ).scalars().one()
        assert str(purchase.billed_invoice_line_id) == draft["lines"][0]["id"]

    # Re-running while the supplement is still draft updates it in place and
    # still reports the supplement detail.
    again = await _generate(client, admin_token, 2026, 6)
    assert again["created"] == 0
    assert again["updated"] == 1
    assert len(again["supplements"]) == 1
    supplement_again = again["supplements"][0]
    assert supplement_again["is_new"] is False
    assert supplement_again["prior_invoice_nos"] == [issued_invoice["invoice_no"]]
    assert len(supplement_again["lines"]) == 1
    assert float(supplement_again["lines"][0]["quantity"]) == 3
    assert float(supplement_again["total"]) == 570
    assert len(await _june_invoices(client, admin_token)) == 2


@pytest.mark.asyncio
async def test_generate_after_supplement_issued_is_idempotent(
    client: AsyncClient, admin_token: str, sample_unit: dict
) -> None:
    setup = await _setup_supplement(client, admin_token, sample_unit)
    await _generate(client, admin_token, 2026, 6)

    draft = next(
        inv for inv in await _june_invoices(client, admin_token) if inv["status"] == "draft"
    )
    issued = await client.patch(
        f"/api/tuition-invoices/{draft['id']}",
        json={"status": "issued"},
        headers=_auth(admin_token),
    )
    assert issued.status_code == 200, issued.text
    assert issued.json()["invoice_no"] != setup["issued"]["invoice_no"]

    result = await _generate(client, admin_token, 2026, 6)
    assert result["created"] == 0
    assert result["updated"] == 0
    assert result["deleted"] == 0
    assert result["supplements"] == []
    assert len(await _june_invoices(client, admin_token)) == 2


@pytest.mark.asyncio
async def test_generate_supplement_for_new_monthly_class_after_paid(
    client: AsyncClient, admin_token: str, sample_unit: dict, sample_location: dict
) -> None:
    spu = await _create_spu(client, admin_token)
    monthly = await _create_sku(client, admin_token, spu["id"], price=800)
    await _enroll(
        client,
        admin_token,
        sample_unit["id"],
        monthly["id"],
        start_date="2026-06-01",
        end_date="2026-08-31",
    )
    await _generate(client, admin_token, 2026, 6)
    invoice_id = (await _june_invoices(client, admin_token))[0]["id"]
    await client.patch(
        f"/api/tuition-invoices/{invoice_id}",
        json={"status": "issued"},
        headers=_auth(admin_token),
    )
    receipt = await client.post(
        "/api/tuition-receipts",
        json={
            "location_id": sample_location["id"],
            "unit_id": sample_unit["id"],
            "paid_by": "Cash",
            "receipt_no": "1001",
            "receipt_date": "2026-06-05",
            "invoice_ids": [invoice_id],
        },
        headers=_auth(admin_token),
    )
    assert receipt.status_code == 201, receipt.text

    second = await _create_sku(client, admin_token, spu["id"], price=500)
    await _enroll(
        client,
        admin_token,
        sample_unit["id"],
        second["id"],
        start_date="2026-06-01",
        end_date="2026-08-31",
    )

    result = await _generate(client, admin_token, 2026, 6)
    assert result["created"] == 1
    assert len(result["supplements"]) == 1
    assert float(result["supplements"][0]["total"]) == 500

    paid = await client.get(f"/api/tuition-invoices/{invoice_id}", headers=_auth(admin_token))
    assert paid.json()["status"] == "paid"
    assert float(paid.json()["total"]) == 800


@pytest.mark.asyncio
async def test_generate_reports_credit_needed_after_paid_then_cancel(
    client: AsyncClient, admin_token: str, sample_unit: dict, sample_location: dict
) -> None:
    spu = await _create_spu(client, admin_token)
    monthly = await _create_sku(client, admin_token, spu["id"], price=800)
    enrollment = await _enroll(
        client,
        admin_token,
        sample_unit["id"],
        monthly["id"],
        start_date="2026-06-01",
        end_date="2026-08-31",
    )
    await _generate(client, admin_token, 2026, 6)
    invoice_id = (await _june_invoices(client, admin_token))[0]["id"]
    issued = await client.patch(
        f"/api/tuition-invoices/{invoice_id}",
        json={"status": "issued"},
        headers=_auth(admin_token),
    )
    invoice_no = issued.json()["invoice_no"]
    receipt = await client.post(
        "/api/tuition-receipts",
        json={
            "location_id": sample_location["id"],
            "unit_id": sample_unit["id"],
            "paid_by": "Cash",
            "receipt_no": "1001",
            "receipt_date": "2026-06-05",
            "invoice_ids": [invoice_id],
        },
        headers=_auth(admin_token),
    )
    assert receipt.status_code == 201, receipt.text

    cancel = await client.patch(
        f"/api/course-enrollments/{enrollment['id']}",
        json={"status": "cancelled"},
        headers=_auth(admin_token),
    )
    assert cancel.status_code == 200

    result = await _generate(client, admin_token, 2026, 6)
    assert result["created"] == 0
    assert len(result["needs_credit_note"]) == 1
    entry = result["needs_credit_note"][0]
    assert entry["unit_id"] == sample_unit["id"]
    assert entry["reason"] == "enrollment_cancelled"
    assert float(entry["amount"]) == 800
    assert entry["invoice_no"] == invoice_no
    assert entry["invoice_status"] == "paid"

    paid = await client.get(f"/api/tuition-invoices/{invoice_id}", headers=_auth(admin_token))
    assert float(paid.json()["total"]) == 800


@pytest.mark.asyncio
async def test_generate_supplement_draft_is_deleted_when_no_longer_needed(
    client: AsyncClient, admin_token: str, sample_unit: dict
) -> None:
    setup = await _setup_supplement(client, admin_token, sample_unit)
    result = await _generate(client, admin_token, 2026, 6)
    assert result["created"] == 1

    cancel = await client.patch(
        f"/api/course-enrollments/{setup['per_session_enrollment']['id']}",
        json={"status": "cancelled"},
        headers=_auth(admin_token),
    )
    assert cancel.status_code == 200

    result = await _generate(client, admin_token, 2026, 6)
    assert result["deleted"] == 1

    invoices = await _june_invoices(client, admin_token)
    assert len(invoices) == 1
    assert invoices[0]["id"] == setup["issued"]["id"]
    assert invoices[0]["status"] == "issued"


@pytest.mark.asyncio
async def test_second_draft_for_same_unit_period_rejected(
    client: AsyncClient, admin_token: str, sample_unit: dict, sample_location: dict
) -> None:
    from sqlalchemy.exc import IntegrityError

    from app.models.tuition_invoice import TuitionInvoice

    async with TestSessionLocal() as session:
        session.add(
            TuitionInvoice(
                unit_id=uuid.UUID(sample_unit["id"]),
                location_id=uuid.UUID(sample_location["id"]),
                period_start=date(2026, 6, 1),
                period_end=date(2026, 6, 30),
                status="draft",
                kind="tuition",
                total=100,
            )
        )
        session.add(
            TuitionInvoice(
                unit_id=uuid.UUID(sample_unit["id"]),
                location_id=uuid.UUID(sample_location["id"]),
                period_start=date(2026, 6, 1),
                period_end=date(2026, 6, 30),
                status="draft",
                kind="tuition",
                total=200,
            )
        )
        with pytest.raises(IntegrityError):
            await session.commit()


@pytest.mark.asyncio
async def test_generate_returns_409_on_unique_conflict(
    client: AsyncClient, admin_token: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    from sqlalchemy.exc import IntegrityError

    from app.routers import tuition_invoices as tuition_router

    async def _boom(*_args, **_kwargs):
        raise IntegrityError("INSERT", {}, Exception("uq_tuition_invoices_unit_period"))

    monkeypatch.setattr(tuition_router, "generate_monthly_tuition_invoices", _boom)
    assigned = await client.post(
        "/api/locations",
        json={"name_en": "Generate team"},
        headers=_auth(admin_token),
    )
    assert assigned.status_code == 201, assigned.text

    resp = await client.post(
        "/api/tuition-invoices/generate?year=2026&month=6",
        headers=_auth(admin_token),
    )
    assert resp.status_code == 409


@pytest.mark.asyncio
async def test_list_invoices_paginates_with_total_header(
    client: AsyncClient, admin_token: str, sample_unit: dict, sample_location: dict
) -> None:
    other = await client.post(
        "/api/units",
        json={
            "code": f"STU-{uuid.uuid4().hex[:6]}",
            "full_name": "Second Student",
            "unit_type": "student",
            "registered_location_id": sample_location["id"],
            "scan_location_ids": [sample_location["id"]],
        },
        headers=_auth(admin_token),
    )
    assert other.status_code == 201
    spu = await _create_spu(client, admin_token)
    sku = await _create_sku(client, admin_token, spu["id"])
    await _enroll(
        client, admin_token, sample_unit["id"], sku["id"], start_date="2026-06-01", end_date="2026-06-30"
    )
    await _enroll(
        client, admin_token, other.json()["id"], sku["id"], start_date="2026-06-01", end_date="2026-06-30"
    )
    await client.post(
        "/api/tuition-invoices/generate?year=2026&month=6",
        headers=_auth(admin_token),
    )

    page1 = await client.get(
        "/api/tuition-invoices?year=2026&month=6&page=1&page_size=1",
        headers=_auth(admin_token),
    )
    assert page1.status_code == 200
    assert page1.headers.get("X-Total-Count") == "2"
    assert len(page1.json()) == 1

    page2 = await client.get(
        "/api/tuition-invoices?year=2026&month=6&page=2&page_size=1",
        headers=_auth(admin_token),
    )
    assert len(page2.json()) == 1
    assert page1.json()[0]["id"] != page2.json()[0]["id"]


@pytest.mark.asyncio
async def test_generate_skips_inactive_sku(
    client: AsyncClient, admin_token: str, sample_unit: dict
) -> None:
    spu = await _create_spu(client, admin_token)
    sku = await _create_sku(client, admin_token, spu["id"])
    await _enroll(
        client,
        admin_token,
        sample_unit["id"],
        sku["id"],
        start_date="2026-06-01",
        end_date="2026-06-30",
    )
    deactivate = await client.patch(
        f"/api/course-skus/{sku['id']}",
        json={"is_active": False},
        headers=_auth(admin_token),
    )
    assert deactivate.status_code == 200

    resp = await client.post(
        "/api/tuition-invoices/generate?year=2026&month=6",
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200
    assert resp.json()["created"] == 0
    listed = await client.get(
        "/api/tuition-invoices?year=2026&month=6",
        headers=_auth(admin_token),
    )
    assert listed.json() == []


@pytest.mark.asyncio
async def test_generate_skips_inactive_student(
    client: AsyncClient, admin_token: str, sample_unit: dict
) -> None:
    spu = await _create_spu(client, admin_token)
    sku = await _create_sku(client, admin_token, spu["id"])
    await _enroll(
        client,
        admin_token,
        sample_unit["id"],
        sku["id"],
        start_date="2026-06-01",
        end_date="2026-06-30",
    )
    deactivate = await client.patch(
        f"/api/units/{sample_unit['id']}",
        json={"is_active": False},
        headers=_auth(admin_token),
    )
    assert deactivate.status_code == 200

    resp = await client.post(
        "/api/tuition-invoices/generate?year=2026&month=6",
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200
    assert resp.json()["created"] == 0
    listed = await client.get(
        "/api/tuition-invoices?year=2026&month=6",
        headers=_auth(admin_token),
    )
    assert listed.json() == []


@pytest.mark.asyncio
async def test_invoice_rejects_unknown_status(
    client: AsyncClient, admin_token: str, sample_unit: dict
) -> None:
    spu = await _create_spu(client, admin_token)
    sku = await _create_sku(client, admin_token, spu["id"])
    await _enroll(
        client,
        admin_token,
        sample_unit["id"],
        sku["id"],
        start_date="2026-06-01",
        end_date="2026-06-30",
    )
    await client.post(
        "/api/tuition-invoices/generate?year=2026&month=6",
        headers=_auth(admin_token),
    )
    invoice_id = (
        await client.get("/api/tuition-invoices?year=2026&month=6", headers=_auth(admin_token))
    ).json()[0]["id"]
    resp = await client.patch(
        f"/api/tuition-invoices/{invoice_id}",
        json={"status": "nope"},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 422


async def _create_staff(client: AsyncClient, admin_token: str, location_id: str) -> dict:
    resp = await client.post(
        "/api/units",
        json={
            "code": f"STF-{uuid.uuid4().hex[:6]}",
            "full_name": "Test Teacher",
            "unit_type": "staff",
            "registered_location_id": location_id,
            "scan_location_ids": [location_id],
        },
        headers=_auth(admin_token),
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


async def _create_student(
    client: AsyncClient, admin_token: str, location_id: str, name: str
) -> dict:
    resp = await client.post(
        "/api/units",
        json={
            "code": f"STU-{uuid.uuid4().hex[:6]}",
            "full_name": name,
            "unit_type": "student",
            "registered_location_id": location_id,
            "scan_location_ids": [location_id],
        },
        headers=_auth(admin_token),
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


@pytest.mark.asyncio
async def test_sku_staff_assignment(
    client: AsyncClient, admin_token: str, sample_unit: dict, sample_location: dict
) -> None:
    staff = await _create_staff(client, admin_token, sample_location["id"])
    spu = await _create_spu(client, admin_token)
    sku = await _create_sku(client, admin_token, spu["id"], staff_id=staff["id"])
    assert sku["staff_id"] == staff["id"]

    cleared = await client.patch(
        f"/api/course-skus/{sku['id']}",
        json={"staff_id": None},
        headers=_auth(admin_token),
    )
    assert cleared.status_code == 200, cleared.text
    assert cleared.json()["staff_id"] is None

    bad = await client.patch(
        f"/api/course-skus/{sku['id']}",
        json={"staff_id": sample_unit["id"]},
        headers=_auth(admin_token),
    )
    assert bad.status_code == 422


def test_line_from_enrollment_uses_enrollment_unit_price_override() -> None:
    sku = SimpleNamespace(id=uuid.uuid4(), code="PRIV", name_zh="私補", price=None, billing_unit="monthly")
    enrollment = SimpleNamespace(id=uuid.uuid4(), sku=sku, purchased_quantity=None, unit_price=550, purchases=[])
    line = _one_line(enrollment)
    assert line is not None
    assert float(line.unit_price) == 550
    assert float(line.amount) == 550


def test_line_from_enrollment_skips_when_no_price_anywhere() -> None:
    sku = SimpleNamespace(id=uuid.uuid4(), code="PRIV", name_zh="私補", price=None, billing_unit="monthly")
    enrollment = SimpleNamespace(id=uuid.uuid4(), sku=sku, purchased_quantity=None, unit_price=None, purchases=[])
    assert _one_line(enrollment) is None


@pytest.mark.asyncio
async def test_generate_uses_enrollment_price_for_unpriced_sku(
    client: AsyncClient, admin_token: str, sample_unit: dict
) -> None:
    spu = await _create_spu(client, admin_token)
    sku = await _create_sku(client, admin_token, spu["id"], price=None)
    await _enroll(
        client,
        admin_token,
        sample_unit["id"],
        sku["id"],
        start_date="2026-06-01",
        end_date="2026-08-31",
        unit_price=550,
    )

    resp = await client.post(
        "/api/tuition-invoices/generate?year=2026&month=6",
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["created"] == 1

    invoice = (
        await client.get("/api/tuition-invoices?year=2026&month=6", headers=_auth(admin_token))
    ).json()[0]
    assert float(invoice["total"]) == 550
    assert float(invoice["lines"][0]["unit_price"]) == 550


@pytest.mark.asyncio
async def test_generate_skips_enrollment_with_no_price_anywhere(
    client: AsyncClient, admin_token: str, sample_unit: dict
) -> None:
    spu = await _create_spu(client, admin_token)
    sku = await _create_sku(client, admin_token, spu["id"], price=None)
    await _enroll(
        client,
        admin_token,
        sample_unit["id"],
        sku["id"],
        start_date="2026-06-01",
        end_date="2026-08-31",
    )

    resp = await client.post(
        "/api/tuition-invoices/generate?year=2026&month=6",
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["created"] == 0


@pytest.mark.asyncio
async def test_issue_invoice_auto_assigns_number(
    client: AsyncClient, admin_token: str, sample_unit: dict
) -> None:
    spu = await _create_spu(client, admin_token)
    sku = await _create_sku(client, admin_token, spu["id"])
    await _enroll(
        client,
        admin_token,
        sample_unit["id"],
        sku["id"],
        start_date="2026-06-01",
        end_date="2026-06-30",
    )
    await client.post(
        "/api/tuition-invoices/generate?year=2026&month=6",
        headers=_auth(admin_token),
    )
    invoice_id = (
        await client.get("/api/tuition-invoices?year=2026&month=6", headers=_auth(admin_token))
    ).json()[0]["id"]

    peek = (
        await client.get(
            f"/api/tuition-invoices/next-no?location_id={sample_unit['registered_location_id']}",
            headers=_auth(admin_token),
        )
    ).json()["next_no"]

    resp = await client.patch(
        f"/api/tuition-invoices/{invoice_id}",
        json={"status": "issued"},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["invoice_no"] == str(peek)
    assert body["issued_at"] is not None

    peek_after = (
        await client.get(
            f"/api/tuition-invoices/next-no?location_id={sample_unit['registered_location_id']}",
            headers=_auth(admin_token),
        )
    ).json()["next_no"]
    assert peek_after == peek + 1


@pytest.mark.asyncio
async def test_allocate_invoice_no_increments(
    client: AsyncClient, admin_token: str, sample_location: dict
) -> None:
    loc = sample_location["id"]
    first = (
        await client.post(
            f"/api/tuition-invoices/allocate-no?location_id={loc}",
            headers=_auth(admin_token),
        )
    ).json()["next_no"]
    second = (
        await client.post(
            f"/api/tuition-invoices/allocate-no?location_id={loc}",
            headers=_auth(admin_token),
        )
    ).json()["next_no"]
    assert second == first + 1


@pytest.mark.asyncio
async def test_duplicate_invoice_no_rejected(
    client: AsyncClient, admin_token: str, sample_unit: dict, sample_location: dict
) -> None:
    student_b = await _create_student(client, admin_token, sample_location["id"], "Student B")
    spu = await _create_spu(client, admin_token)
    sku = await _create_sku(client, admin_token, spu["id"])
    for student in (sample_unit, student_b):
        await _enroll(
            client,
            admin_token,
            student["id"],
            sku["id"],
            start_date="2026-06-01",
            end_date="2026-06-30",
        )
    await client.post(
        "/api/tuition-invoices/generate?year=2026&month=6",
        headers=_auth(admin_token),
    )
    invoices = (
        await client.get("/api/tuition-invoices?year=2026&month=6", headers=_auth(admin_token))
    ).json()
    assert len(invoices) == 2

    first = await client.patch(
        f"/api/tuition-invoices/{invoices[0]['id']}",
        json={"status": "issued", "invoice_no": "77"},
        headers=_auth(admin_token),
    )
    assert first.status_code == 200, first.text

    dupe = await client.patch(
        f"/api/tuition-invoices/{invoices[1]['id']}",
        json={"status": "issued", "invoice_no": "77"},
        headers=_auth(admin_token),
    )
    assert dupe.status_code == 409


async def _top_up(
    client: AsyncClient,
    admin_token: str,
    enrollment_id: str,
    quantity: int,
    price: float,
    purchased_at: str,
) -> dict:
    resp = await client.post(
        f"/api/course-enrollments/{enrollment_id}/purchases",
        json={
            "purchased_quantity": quantity,
            "unit_price": price,
            "purchased_at": purchased_at,
        },
        headers=_auth(admin_token),
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


async def _generate(
    client: AsyncClient,
    admin_token: str,
    year: int,
    month: int,
    location_id: str | None = None,
) -> dict:
    params: dict[str, int | str] = {"year": year, "month": month}
    if location_id is not None:
        params["location_id"] = location_id
    resp = await client.post(
        "/api/tuition-invoices/generate",
        params=params,
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


async def _june_invoices(client: AsyncClient, admin_token: str, month: int = 6) -> list[dict]:
    listed = await client.get(
        f"/api/tuition-invoices?year=2026&month={month}",
        headers=_auth(admin_token),
    )
    assert listed.status_code == 200, listed.text
    return listed.json()


@pytest.mark.asyncio
async def test_invoice_numbers_are_per_location(
    client: AsyncClient,
    admin_token: str,
    sample_unit: dict,
    sample_location: dict,
    sample_location_b: dict,
) -> None:
    student_b = await _create_student(client, admin_token, sample_location_b["id"], "Student B")
    spu = await _create_spu(client, admin_token)
    sku = await _create_sku(client, admin_token, spu["id"])
    for student in (sample_unit, student_b):
        await _enroll(
            client, admin_token, student["id"], sku["id"],
            start_date="2026-06-01", end_date="2026-06-30",
        )
    await _generate(client, admin_token, 2026, 6)
    invoices = await _june_invoices(client, admin_token)
    assert len(invoices) == 2
    by_location = {inv["location_id"]: inv for inv in invoices}

    issued_a = await client.patch(
        f"/api/tuition-invoices/{by_location[sample_location['id']]['id']}",
        json={"status": "issued"},
        headers=_auth(admin_token),
    )
    assert issued_a.status_code == 200, issued_a.text
    assert issued_a.json()["invoice_no"] == "1"

    issued_b = await client.patch(
        f"/api/tuition-invoices/{by_location[sample_location_b['id']]['id']}",
        json={"status": "issued"},
        headers=_auth(admin_token),
    )
    assert issued_b.status_code == 200, issued_b.text
    assert issued_b.json()["invoice_no"] == "1"

    student_c = await _create_student(client, admin_token, sample_location["id"], "Student C")
    await _enroll(
        client, admin_token, student_c["id"], sku["id"],
        start_date="2026-06-01", end_date="2026-06-30",
    )
    await _generate(client, admin_token, 2026, 6)
    invoice_c = next(
        inv for inv in await _june_invoices(client, admin_token) if inv["unit_id"] == student_c["id"]
    )
    dupe = await client.patch(
        f"/api/tuition-invoices/{invoice_c['id']}",
        json={"status": "issued", "invoice_no": "1"},
        headers=_auth(admin_token),
    )
    assert dupe.status_code == 409


@pytest.mark.asyncio
async def test_next_no_uses_invoice_location(
    client: AsyncClient,
    admin_token: str,
    sample_unit: dict,
    sample_location: dict,
    sample_location_b: dict,
) -> None:
    student_b = await _create_student(client, admin_token, sample_location_b["id"], "Student B")
    spu = await _create_spu(client, admin_token)
    sku = await _create_sku(client, admin_token, spu["id"])
    for student in (sample_unit, student_b):
        await _enroll(
            client, admin_token, student["id"], sku["id"],
            start_date="2026-06-01", end_date="2026-06-30",
        )
    await _generate(client, admin_token, 2026, 6)
    invoices = await _june_invoices(client, admin_token)
    invoice_a = next(inv for inv in invoices if inv["unit_id"] == sample_unit["id"])
    issued = await client.patch(
        f"/api/tuition-invoices/{invoice_a['id']}",
        json={"status": "issued"},
        headers=_auth(admin_token),
    )
    assert issued.status_code == 200, issued.text

    next_b = await client.get(
        f"/api/tuition-invoices/next-no?location_id={sample_location_b['id']}",
        headers=_auth(admin_token),
    )
    assert next_b.status_code == 200
    assert next_b.json()["next_no"] == 1


@pytest.mark.asyncio
async def test_enroll_per_session_creates_initial_purchase(
    client: AsyncClient, admin_token: str, sample_unit: dict
) -> None:
    spu = await _create_spu(client, admin_token)
    sku = await _create_sku(client, admin_token, spu["id"], billing_unit="per_session", price=150)
    enrollment = await _enroll(
        client, admin_token, sample_unit["id"], sku["id"],
        start_date="2026-06-01", purchased_quantity=8,
    )

    fetched = await client.get(
        f"/api/course-enrollments/{enrollment['id']}",
        headers=_auth(admin_token),
    )
    assert fetched.status_code == 200, fetched.text
    purchases = fetched.json()["purchases"]
    assert len(purchases) == 1
    assert purchases[0]["purchased_quantity"] == 8
    assert float(purchases[0]["unit_price"]) == 150


@pytest.mark.asyncio
async def test_topup_bills_only_unbilled_purchase(
    client: AsyncClient, admin_token: str, sample_unit: dict
) -> None:
    spu = await _create_spu(client, admin_token)
    sku = await _create_sku(client, admin_token, spu["id"], billing_unit="per_session", price=150)
    enrollment = await _enroll(
        client, admin_token, sample_unit["id"], sku["id"],
        start_date="2026-06-01", purchased_quantity=8,
    )

    await _generate(client, admin_token, 2026, 6)
    invoice_id = (await _june_invoices(client, admin_token))[0]["id"]
    issued = await client.patch(
        f"/api/tuition-invoices/{invoice_id}",
        json={"status": "issued"},
        headers=_auth(admin_token),
    )
    assert issued.status_code == 200, issued.text

    await _top_up(client, admin_token, enrollment["id"], 4, 150, "2026-07-10")

    july = await _generate(client, admin_token, 2026, 7)
    assert july["created"] == 1
    july_invoices = await _june_invoices(client, admin_token, month=7)
    assert len(july_invoices) == 1
    assert len(july_invoices[0]["lines"]) == 1
    line = july_invoices[0]["lines"][0]
    assert float(line["quantity"]) == 4
    assert float(line["amount"]) == 600

    again = await _generate(client, admin_token, 2026, 7)
    assert again["updated"] == 1
    july_again = await _june_invoices(client, admin_token, month=7)
    assert len(july_again[0]["lines"]) == 1
    assert float(july_again[0]["lines"][0]["quantity"]) == 4

    august = await _generate(client, admin_token, 2026, 8)
    assert august["created"] == 0
    assert (await _june_invoices(client, admin_token, month=8)) == []


@pytest.mark.asyncio
async def test_topup_before_first_generate_bills_both(
    client: AsyncClient, admin_token: str, sample_unit: dict
) -> None:
    spu = await _create_spu(client, admin_token)
    sku = await _create_sku(client, admin_token, spu["id"], billing_unit="per_session", price=150)
    enrollment = await _enroll(
        client, admin_token, sample_unit["id"], sku["id"],
        start_date="2026-06-01", purchased_quantity=8,
    )
    await _top_up(client, admin_token, enrollment["id"], 4, 150, "2026-06-15")

    await _generate(client, admin_token, 2026, 6)
    invoices = await _june_invoices(client, admin_token)
    assert len(invoices) == 1
    lines = invoices[0]["lines"]
    assert len(lines) == 2
    assert sum(float(line["quantity"]) for line in lines) == 12


@pytest.mark.asyncio
async def test_void_makes_purchase_billable_again(
    client: AsyncClient, admin_token: str, sample_unit: dict
) -> None:
    spu = await _create_spu(client, admin_token)
    sku = await _create_sku(client, admin_token, spu["id"], billing_unit="per_session", price=150)
    enrollment = await _enroll(
        client, admin_token, sample_unit["id"], sku["id"],
        start_date="2026-06-01", purchased_quantity=8,
    )

    await _generate(client, admin_token, 2026, 6)
    invoice_id = (await _june_invoices(client, admin_token))[0]["id"]
    issued = await client.patch(
        f"/api/tuition-invoices/{invoice_id}",
        json={"status": "issued"},
        headers=_auth(admin_token),
    )
    assert issued.status_code == 200, issued.text
    voided = await client.patch(
        f"/api/tuition-invoices/{invoice_id}",
        json={"status": "void"},
        headers=_auth(admin_token),
    )
    assert voided.status_code == 200, voided.text

    regen = await _generate(client, admin_token, 2026, 6)
    assert regen["updated"] == 1
    invoices = await _june_invoices(client, admin_token)
    assert len(invoices) == 1
    invoice = invoices[0]
    assert invoice["status"] == "draft"
    assert invoice["invoice_no"] is None
    assert len(invoice["lines"]) == 1
    assert float(invoice["lines"][0]["quantity"]) == 8

    new_line_id = uuid.UUID(invoice["lines"][0]["id"])
    async with TestSessionLocal() as session:
        purchase = (
            await session.execute(
                select(EnrollmentPurchase).where(EnrollmentPurchase.enrollment_id == uuid.UUID(enrollment["id"]))
            )
        ).scalars().one()
        assert purchase.billed_invoice_line_id == new_line_id


@pytest.mark.asyncio
async def test_draft_regenerate_relinks_purchase(
    client: AsyncClient, admin_token: str, sample_unit: dict
) -> None:
    spu = await _create_spu(client, admin_token)
    sku = await _create_sku(client, admin_token, spu["id"], billing_unit="per_session", price=150)
    enrollment = await _enroll(
        client, admin_token, sample_unit["id"], sku["id"],
        start_date="2026-06-01", purchased_quantity=8,
    )

    await _generate(client, admin_token, 2026, 6)
    second = await _generate(client, admin_token, 2026, 6)
    assert second["updated"] == 1

    invoices = await _june_invoices(client, admin_token)
    assert len(invoices) == 1
    lines = invoices[0]["lines"]
    assert len(lines) == 1
    current_line_id = uuid.UUID(lines[0]["id"])

    async with TestSessionLocal() as session:
        purchase = (
            await session.execute(
                select(EnrollmentPurchase).where(EnrollmentPurchase.enrollment_id == uuid.UUID(enrollment["id"]))
            )
        ).scalars().one()
        assert purchase.billed_invoice_line_id == current_line_id


@pytest.mark.asyncio
async def test_private_tutoring_topup_without_class_price(
    client: AsyncClient, admin_token: str, sample_unit: dict
) -> None:
    spu = await _create_spu(client, admin_token)
    sku = await _create_sku(client, admin_token, spu["id"], billing_unit="per_session", price=None)
    enrollment = await _enroll(
        client, admin_token, sample_unit["id"], sku["id"],
        start_date="2026-06-01", purchased_quantity=2, unit_price=300,
    )

    await _generate(client, admin_token, 2026, 6)
    invoice = (await _june_invoices(client, admin_token))[0]
    assert float(invoice["lines"][0]["amount"]) == 600

    await _top_up(client, admin_token, enrollment["id"], 1, 350, "2026-07-05")
    await _generate(client, admin_token, 2026, 7)
    july_invoice = (await _june_invoices(client, admin_token, month=7))[0]
    assert len(july_invoice["lines"]) == 1
    assert float(july_invoice["lines"][0]["amount"]) == 350


@pytest.mark.asyncio
async def test_zero_price_topup_creates_zero_line(
    client: AsyncClient, admin_token: str, sample_unit: dict
) -> None:
    spu = await _create_spu(client, admin_token)
    sku = await _create_sku(client, admin_token, spu["id"], billing_unit="per_session", price=150)
    enrollment = await _enroll(
        client, admin_token, sample_unit["id"], sku["id"],
        start_date="2026-06-01", purchased_quantity=8,
    )
    await _top_up(client, admin_token, enrollment["id"], 2, 0, "2026-06-20")

    await _generate(client, admin_token, 2026, 6)
    invoice = (await _june_invoices(client, admin_token))[0]
    amounts = sorted(float(line["amount"]) for line in invoice["lines"])
    assert amounts == [0, 1200]


@pytest.mark.asyncio
async def test_patch_purchased_quantity_is_not_an_enrollment_field(
    client: AsyncClient, admin_token: str, sample_unit: dict
) -> None:
    """Session counts live only on purchases — PATCHing the old field is a no-op."""
    spu = await _create_spu(client, admin_token)
    sku = await _create_sku(client, admin_token, spu["id"], billing_unit="per_session", price=150)
    enrollment = await _enroll(
        client, admin_token, sample_unit["id"], sku["id"],
        start_date="2026-06-01", purchased_quantity=8,
    )

    resp = await client.patch(
        f"/api/course-enrollments/{enrollment['id']}",
        json={"purchased_quantity": 10},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert "purchased_quantity" not in body
    assert [p["purchased_quantity"] for p in body["purchases"]] == [8]


@pytest.mark.asyncio
async def test_enroll_per_session_without_price_creates_unpriced_purchase(
    client: AsyncClient, admin_token: str, sample_unit: dict
) -> None:
    """私補 flow: enroll records the sessions only — price is set at invoice time."""
    spu = await _create_spu(client, admin_token)
    sku = await _create_sku(client, admin_token, spu["id"], billing_unit="per_session", price=None)
    resp = await client.post(
        "/api/course-enrollments",
        json={
            "unit_id": sample_unit["id"],
            "sku_id": sku["id"],
            "purchased_quantity": 10,
        },
        headers=_auth(admin_token),
    )
    assert resp.status_code == 201, resp.text
    purchases = resp.json()["purchases"]
    assert len(purchases) == 1
    assert purchases[0]["purchased_quantity"] == 10
    assert purchases[0]["unit_price"] is None


@pytest.mark.asyncio
async def test_generate_skips_unpriced_purchase(
    client: AsyncClient, admin_token: str, sample_unit: dict
) -> None:
    """Generate cannot price a purchase with no price anywhere — leave it for manual invoice."""
    spu = await _create_spu(client, admin_token)
    sku = await _create_sku(client, admin_token, spu["id"], billing_unit="per_session", price=None)
    await _enroll(
        client, admin_token, sample_unit["id"], sku["id"],
        start_date="2026-06-01", purchased_quantity=10,
    )

    result = await _generate(client, admin_token, 2026, 6)
    assert result["created"] == 0
    assert (await _june_invoices(client, admin_token)) == []


@pytest.mark.asyncio
async def test_manual_invoice_sets_price_for_unpriced_purchase(
    client: AsyncClient, admin_token: str, sample_unit: dict, sample_location: dict
) -> None:
    """私補 flow: enroll sessions only → manual invoice line carries the price."""
    spu = await _create_spu(client, admin_token)
    sku = await _create_sku(client, admin_token, spu["id"], billing_unit="per_session", price=None)
    enrollment = await _enroll(
        client, admin_token, sample_unit["id"], sku["id"],
        start_date="2026-06-01", purchased_quantity=10,
    )
    fetched = await client.get(
        f"/api/course-enrollments/{enrollment['id']}",
        headers=_auth(admin_token),
    )
    purchase = fetched.json()["purchases"][0]
    assert purchase["unit_price"] is None

    resp = await client.post(
        "/api/tuition-invoices/manual",
        json={
            "date": "2026-06-10",
            "location_id": sample_location["id"],
            "unit_id": sample_unit["id"],
            "lines": [
                {
                    "month": "2026-06",
                    "course": "私補",
                    "fee": 199,
                    "qty": 10,
                    "purchase_id": purchase["id"],
                }
            ],
        },
        headers=_auth(admin_token),
    )
    assert resp.status_code == 201, resp.text
    invoice = resp.json()
    assert len(invoice["lines"]) == 1
    line = invoice["lines"][0]
    assert line["billing_unit"] == "per_session"
    assert float(line["unit_price"]) == 199
    assert float(line["quantity"]) == 10
    assert float(line["amount"]) == 1990

    async with TestSessionLocal() as session:
        stored = (
            await session.execute(
                select(EnrollmentPurchase).where(EnrollmentPurchase.id == uuid.UUID(purchase["id"]))
            )
        ).scalars().one()
        assert stored.billed_invoice_line_id == uuid.UUID(line["id"])
        assert float(stored.unit_price) == 199


@pytest.mark.asyncio
async def test_delete_per_session_enrollment_with_purchases(
    client: AsyncClient, admin_token: str, sample_unit: dict
) -> None:
    spu = await _create_spu(client, admin_token)
    sku = await _create_sku(client, admin_token, spu["id"], billing_unit="per_session", price=150)
    enrollment = await _enroll(
        client, admin_token, sample_unit["id"], sku["id"],
        start_date="2026-06-01", purchased_quantity=8,
    )
    await _top_up(client, admin_token, enrollment["id"], 4, 150, "2026-07-10")

    resp = await client.delete(
        f"/api/course-enrollments/{enrollment['id']}",
        headers=_auth(admin_token),
    )
    assert resp.status_code == 204, resp.text

    async with TestSessionLocal() as session:
        remaining = (
            await session.execute(
                select(EnrollmentPurchase).where(EnrollmentPurchase.enrollment_id == uuid.UUID(enrollment["id"]))
            )
        ).scalars().all()
        assert remaining == []


@pytest.mark.asyncio
async def test_delete_enrollment_blocked_when_billed(
    client: AsyncClient, admin_token: str, sample_unit: dict
) -> None:
    spu = await _create_spu(client, admin_token)
    sku = await _create_sku(client, admin_token, spu["id"], billing_unit="per_session", price=150)
    enrollment = await _enroll(
        client, admin_token, sample_unit["id"], sku["id"],
        start_date="2026-06-01", purchased_quantity=8,
    )
    await _generate(client, admin_token, 2026, 6)

    resp = await client.delete(
        f"/api/course-enrollments/{enrollment['id']}",
        headers=_auth(admin_token),
    )
    assert resp.status_code == 409, resp.text
    detail = str(resp.json()["detail"]).lower()
    assert "unenroll" in detail or "billed" in detail


@pytest.mark.asyncio
async def test_manual_invoice_bills_unbilled_purchase(
    client: AsyncClient, admin_token: str, sample_unit: dict, sample_location: dict
) -> None:
    spu = await _create_spu(client, admin_token)
    sku = await _create_sku(client, admin_token, spu["id"], billing_unit="per_session", price=150)
    enrollment = await _enroll(
        client, admin_token, sample_unit["id"], sku["id"],
        start_date="2026-06-01", purchased_quantity=8,
    )
    fetched = await client.get(
        f"/api/course-enrollments/{enrollment['id']}",
        headers=_auth(admin_token),
    )
    purchase_id = fetched.json()["purchases"][0]["id"]

    resp = await client.post(
        "/api/tuition-invoices/manual",
        json={
            "date": "2026-06-10",
            "location_id": sample_location["id"],
            "unit_id": sample_unit["id"],
            "lines": [
                {
                    "month": "2026-06",
                    "course": "Test sessions",
                    "fee": 150,
                    "qty": 8,
                    "purchase_id": purchase_id,
                }
            ],
        },
        headers=_auth(admin_token),
    )
    assert resp.status_code == 201, resp.text
    invoice = resp.json()
    assert invoice["status"] == "issued"
    assert invoice["invoice_no"] is not None
    assert len(invoice["lines"]) == 1
    line = invoice["lines"][0]
    assert line["billing_unit"] == "per_session"
    assert float(line["amount"]) == 1200
    assert line["purchase_id"] == purchase_id

    async with TestSessionLocal() as session:
        purchase = (
            await session.execute(
                select(EnrollmentPurchase).where(EnrollmentPurchase.id == uuid.UUID(purchase_id))
            )
        ).scalars().one()
        assert purchase.billed_invoice_line_id == uuid.UUID(line["id"])

    # A later Generate must not bill the same purchase again.
    result = await _generate(client, admin_token, 2026, 7)
    assert result["created"] == 0
    assert (await _june_invoices(client, admin_token, month=7)) == []


@pytest.mark.asyncio
async def test_manual_invoice_rejects_already_billed_purchase(
    client: AsyncClient, admin_token: str, sample_unit: dict, sample_location: dict
) -> None:
    spu = await _create_spu(client, admin_token)
    sku = await _create_sku(client, admin_token, spu["id"], billing_unit="per_session", price=150)
    enrollment = await _enroll(
        client, admin_token, sample_unit["id"], sku["id"],
        start_date="2026-06-01", purchased_quantity=8,
    )
    await _generate(client, admin_token, 2026, 6)
    fetched = await client.get(
        f"/api/course-enrollments/{enrollment['id']}",
        headers=_auth(admin_token),
    )
    purchase_id = fetched.json()["purchases"][0]["id"]

    resp = await client.post(
        "/api/tuition-invoices/manual",
        json={
            "date": "2026-06-10",
            "location_id": sample_location["id"],
            "unit_id": sample_unit["id"],
            "lines": [
                {
                    "month": "2026-06",
                    "course": "Test sessions",
                    "fee": 150,
                    "qty": 8,
                    "purchase_id": purchase_id,
                }
            ],
        },
        headers=_auth(admin_token),
    )
    assert resp.status_code == 409


@pytest.mark.asyncio
async def test_manual_invoice_rejects_duplicate_purchase_on_one_invoice(
    client: AsyncClient, admin_token: str, sample_unit: dict, sample_location: dict
) -> None:
    spu = await _create_spu(client, admin_token)
    sku = await _create_sku(client, admin_token, spu["id"], billing_unit="per_session", price=150)
    enrollment = await _enroll(
        client, admin_token, sample_unit["id"], sku["id"],
        start_date="2026-06-01", purchased_quantity=8,
    )
    fetched = await client.get(
        f"/api/course-enrollments/{enrollment['id']}",
        headers=_auth(admin_token),
    )
    purchase_id = fetched.json()["purchases"][0]["id"]

    line = {"month": "2026-06", "course": "Test sessions", "fee": 150, "qty": 8, "purchase_id": purchase_id}
    resp = await client.post(
        "/api/tuition-invoices/manual",
        json={
            "date": "2026-06-10",
            "location_id": sample_location["id"],
            "unit_id": sample_unit["id"],
            "lines": [line, dict(line)],
        },
        headers=_auth(admin_token),
    )
    assert resp.status_code == 422, resp.text


@pytest.mark.asyncio
async def test_manual_invoice_rejects_purchase_on_walk_in_invoice(
    client: AsyncClient, admin_token: str, sample_unit: dict, sample_location: dict
) -> None:
    spu = await _create_spu(client, admin_token)
    sku = await _create_sku(client, admin_token, spu["id"], billing_unit="per_session", price=150)
    enrollment = await _enroll(
        client, admin_token, sample_unit["id"], sku["id"],
        start_date="2026-06-01", purchased_quantity=8,
    )
    fetched = await client.get(
        f"/api/course-enrollments/{enrollment['id']}",
        headers=_auth(admin_token),
    )
    purchase_id = fetched.json()["purchases"][0]["id"]

    resp = await client.post(
        "/api/tuition-invoices/manual",
        json={
            "date": "2026-06-10",
            "location_id": sample_location["id"],
            "manual_student_name": "Walk-in guest",
            "lines": [
                {"month": "2026-06", "course": "Sessions", "fee": 150, "qty": 8, "purchase_id": purchase_id}
            ],
        },
        headers=_auth(admin_token),
    )
    assert resp.status_code == 422, resp.text


@pytest.mark.asyncio
async def test_manual_invoice_rebills_purchase_after_void(
    client: AsyncClient, admin_token: str, sample_unit: dict, sample_location: dict
) -> None:
    spu = await _create_spu(client, admin_token)
    sku = await _create_sku(client, admin_token, spu["id"], billing_unit="per_session", price=150)
    enrollment = await _enroll(
        client, admin_token, sample_unit["id"], sku["id"],
        start_date="2026-06-01", purchased_quantity=8,
    )
    fetched = await client.get(
        f"/api/course-enrollments/{enrollment['id']}",
        headers=_auth(admin_token),
    )
    purchase_id = fetched.json()["purchases"][0]["id"]

    payload = {
        "date": "2026-06-10",
        "location_id": sample_location["id"],
        "unit_id": sample_unit["id"],
        "lines": [
            {
                "month": "2026-06",
                "course": "Test sessions",
                "fee": 150,
                "qty": 8,
                "purchase_id": purchase_id,
            }
        ],
    }
    first = await client.post("/api/tuition-invoices/manual", json=payload, headers=_auth(admin_token))
    assert first.status_code == 201, first.text

    voided = await client.patch(
        f"/api/tuition-invoices/{first.json()['id']}",
        json={"status": "void"},
        headers=_auth(admin_token),
    )
    assert voided.status_code == 200, voided.text

    async with TestSessionLocal() as session:
        purchase = (
            await session.execute(
                select(EnrollmentPurchase).where(EnrollmentPurchase.id == uuid.UUID(purchase_id))
            )
        ).scalars().one()
        assert purchase.billed_invoice_line_id is None

    # The package can be billed again on a new manual invoice.
    second = await client.post("/api/tuition-invoices/manual", json=payload, headers=_auth(admin_token))
    assert second.status_code == 201, second.text
    assert second.json()["invoice_no"] != first.json()["invoice_no"]


@pytest.mark.asyncio
async def test_invoice_line_includes_staff_name(
    client: AsyncClient, admin_token: str, sample_unit: dict, sample_location: dict
) -> None:
    staff = await _create_staff(client, admin_token, sample_location["id"])
    spu = await _create_spu(client, admin_token)
    sku = await _create_sku(client, admin_token, spu["id"], staff_id=staff["id"])
    await _enroll(
        client,
        admin_token,
        sample_unit["id"],
        sku["id"],
        start_date="2026-06-01",
        end_date="2026-08-31",
    )

    await client.post(
        "/api/tuition-invoices/generate?year=2026&month=6",
        headers=_auth(admin_token),
    )
    listed = await client.get(
        "/api/tuition-invoices?year=2026&month=6",
        headers=_auth(admin_token),
    )
    line = listed.json()[0]["lines"][0]
    assert line["staff_name"] == "Test Teacher"


@pytest.mark.asyncio
async def test_manual_invoice_line_stores_staff_name(
    client: AsyncClient, admin_token: str, sample_unit: dict, sample_location: dict
) -> None:
    resp = await client.post(
        "/api/tuition-invoices/manual",
        json={
            "date": "2026-06-10",
            "location_id": sample_location["id"],
            "unit_id": sample_unit["id"],
            "lines": [
                {"month": "Jun-26", "course": "私補", "fee": 500, "qty": 1, "staff_name": "Miss Chan"},
            ],
        },
        headers=_auth(admin_token),
    )
    assert resp.status_code == 201, resp.text
    line = resp.json()["lines"][0]
    assert line["staff_name"] == "Miss Chan"


@pytest.mark.asyncio
async def test_generate_per_session_skips_prior_month_and_reports_leftover(
    client: AsyncClient, admin_token: str, sample_unit: dict
) -> None:
    spu = await _create_spu(client, admin_token)
    sku = await _create_sku(client, admin_token, spu["id"], billing_unit="per_session", price=150)
    await _enroll(
        client, admin_token, sample_unit["id"], sku["id"],
        start_date="2026-06-01", purchased_quantity=8,
    )

    july = await _generate(client, admin_token, 2026, 7)
    assert july["created"] == 0
    assert july["leftover_unbilled"] == 1
    assert july["leftover_purchases"][0]["purchased_at"] == "2026-06-01"
    assert (await _june_invoices(client, admin_token, month=7)) == []


@pytest.mark.asyncio
async def test_generate_reports_leftover_after_enrollment_ended(
    client: AsyncClient, admin_token: str, sample_unit: dict
) -> None:
    spu = await _create_spu(client, admin_token)
    sku = await _create_sku(client, admin_token, spu["id"], billing_unit="per_session", price=150)
    await _enroll(
        client, admin_token, sample_unit["id"], sku["id"],
        start_date="2026-06-01", end_date="2026-06-30", purchased_quantity=8,
    )

    july = await _generate(client, admin_token, 2026, 7)
    assert july["created"] == 0
    assert july["leftover_unbilled"] == 1


@pytest.mark.asyncio
async def test_generate_respects_location_and_does_not_delete_other_campus_drafts(
    client: AsyncClient,
    admin_token: str,
    sample_unit: dict,
    sample_location: dict,
    sample_location_b: dict,
) -> None:
    student_b = await _create_student(client, admin_token, sample_location_b["id"], "Student B")
    spu = await _create_spu(client, admin_token)
    sku = await _create_sku(client, admin_token, spu["id"])
    for student in (sample_unit, student_b):
        await _enroll(
            client, admin_token, student["id"], sku["id"],
            start_date="2026-06-01", end_date="2026-06-30",
        )

    first = await _generate(client, admin_token, 2026, 6, location_id=sample_location["id"])
    assert first["created"] == 1
    invoices = await _june_invoices(client, admin_token)
    assert len(invoices) == 1
    assert invoices[0]["location_id"] == sample_location["id"]

    second = await _generate(client, admin_token, 2026, 6, location_id=sample_location_b["id"])
    assert second["created"] == 1
    assert second["deleted"] == 0
    after = await _june_invoices(client, admin_token)
    assert len(after) == 2
    locations = {inv["location_id"] for inv in after}
    assert locations == {sample_location["id"], sample_location_b["id"]}


@pytest.mark.asyncio
async def test_cpa_generate_splits_one_student_by_service_team(
    client: AsyncClient,
    admin_token: str,
    sample_unit: dict,
    sample_location: dict,
    sample_location_b: dict,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "APP_BRAND", "cpa")
    home = await _create_spu(client, admin_token, sample_location["id"])
    other = await _create_spu(client, admin_token, sample_location_b["id"])
    sku_home = await _create_sku(client, admin_token, home["id"], price=800)
    sku_other = await _create_sku(client, admin_token, other["id"], price=150)
    for sku_id in (sku_home["id"], sku_other["id"]):
        await _enroll(
            client, admin_token, sample_unit["id"], sku_id,
            start_date="2026-06-01", end_date="2026-06-30",
        )

    created = await _generate(client, admin_token, 2026, 6)
    assert created["created"] == 2
    invoices = await _june_invoices(client, admin_token)
    assert len(invoices) == 2
    by_location = {inv["location_id"]: inv for inv in invoices}
    assert float(by_location[sample_location["id"]]["total"]) == 800
    assert float(by_location[sample_location_b["id"]]["total"]) == 150
    assert sample_unit["registered_location_id"] == sample_location["id"]

    again = await _generate(client, admin_token, 2026, 6, location_id=sample_location_b["id"])
    assert again["created"] == 0
    assert again["deleted"] == 0
    assert len(await _june_invoices(client, admin_token)) == 2


@pytest.mark.asyncio
async def test_cpa_team_generate_ignores_other_team_issued_invoice(
    client: AsyncClient,
    admin_token: str,
    sample_unit: dict,
    sample_location: dict,
    sample_location_b: dict,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "APP_BRAND", "cpa")
    home = await _create_spu(client, admin_token, sample_location["id"])
    other = await _create_spu(client, admin_token, sample_location_b["id"])
    sku_home = await _create_sku(client, admin_token, home["id"], price=800)
    sku_other = await _create_sku(client, admin_token, other["id"], price=150)
    for sku_id in (sku_home["id"], sku_other["id"]):
        await _enroll(
            client, admin_token, sample_unit["id"], sku_id,
            start_date="2026-06-01", end_date="2026-06-30",
        )
    await _generate(client, admin_token, 2026, 6)
    home_invoice = next(
        inv for inv in await _june_invoices(client, admin_token)
        if inv["location_id"] == sample_location["id"]
    )
    issued = await client.patch(
        f"/api/tuition-invoices/{home_invoice['id']}",
        json={"status": "issued"},
        headers=_auth(admin_token),
    )
    assert issued.status_code == 200, issued.text

    for team_id in (sample_location["id"], sample_location_b["id"]):
        result = await _generate(client, admin_token, 2026, 6, location_id=team_id)
        assert result["needs_credit_note"] == []


@pytest.mark.asyncio
async def test_cpa_team_generate_keeps_other_team_line_on_old_draft(
    client: AsyncClient,
    admin_token: str,
    sample_unit: dict,
    sample_location: dict,
    sample_location_b: dict,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    home = await _create_spu(client, admin_token, sample_location["id"])
    other = await _create_spu(client, admin_token, sample_location_b["id"])
    sku_home = await _create_sku(client, admin_token, home["id"], price=800)
    sku_other = await _create_sku(client, admin_token, other["id"], price=150)
    for sku_id in (sku_home["id"], sku_other["id"]):
        await _enroll(
            client, admin_token, sample_unit["id"], sku_id,
            start_date="2026-06-01", end_date="2026-06-30",
        )
    # Aqua rules leave the old draft on the registered team with both lines.
    await _generate(client, admin_token, 2026, 6)
    [old_draft] = await _june_invoices(client, admin_token)
    assert float(old_draft["total"]) == 950

    monkeypatch.setattr(settings, "APP_BRAND", "cpa")
    await _generate(client, admin_token, 2026, 6, location_id=sample_location["id"])
    [kept] = await _june_invoices(client, admin_token)
    assert kept["location_id"] == sample_location["id"]
    assert float(kept["total"]) == 950

    await _generate(client, admin_token, 2026, 6, location_id=sample_location_b["id"])
    by_location = {inv["location_id"]: inv for inv in await _june_invoices(client, admin_token)}
    assert float(by_location[sample_location["id"]]["total"]) == 800
    assert float(by_location[sample_location_b["id"]]["total"]) == 150


@pytest.mark.asyncio
async def test_patch_replaces_lines_on_issued_invoice(
    client: AsyncClient, admin_token: str, sample_unit: dict, sample_location: dict
) -> None:
    created = await client.post(
        "/api/tuition-invoices/manual",
        json={
            "date": "2026-09-02",
            "location_id": sample_location["id"],
            "unit_id": sample_unit["id"],
            "invoice_no": "2683",
            "lines": [{"month": "2026-09", "course": "功課輔導班", "fee": 1900, "qty": 1}],
        },
        headers=_auth(admin_token),
    )
    assert created.status_code == 201, created.text
    invoice_id = created.json()["id"]

    patched = await client.patch(
        f"/api/tuition-invoices/{invoice_id}",
        json={
            "lines": [
                {"month": "2026-09", "course": "功課輔導班", "fee": 1800, "qty": 1},
                {"month": "2026-09", "course": "專補", "fee": 215, "qty": 4},
            ]
        },
        headers=_auth(admin_token),
    )
    assert patched.status_code == 200, patched.text
    body = patched.json()
    assert body["invoice_no"] == "2683"
    assert body["status"] == "issued"
    assert float(body["total"]) == 2660
    assert len(body["lines"]) == 2


@pytest.mark.asyncio
async def test_patch_keeps_purchase_link_on_issued_invoice(
    client: AsyncClient, admin_token: str, sample_unit: dict, sample_location: dict
) -> None:
    spu = await _create_spu(client, admin_token)
    sku = await _create_sku(client, admin_token, spu["id"], billing_unit="per_session", price=150)
    enrollment = await _enroll(
        client, admin_token, sample_unit["id"], sku["id"],
        start_date="2026-06-01", purchased_quantity=8,
    )
    purchase_id = enrollment["purchases"][0]["id"]
    created = await client.post(
        "/api/tuition-invoices/manual",
        json={
            "date": "2026-09-02",
            "location_id": sample_location["id"],
            "unit_id": sample_unit["id"],
            "lines": [{
                "month": "2026-09",
                "course": "堂費",
                "fee": 150,
                "qty": 8,
                "purchase_id": purchase_id,
            }],
        },
        headers=_auth(admin_token),
    )
    assert created.status_code == 201, created.text
    invoice = created.json()
    assert invoice["lines"][0]["purchase_id"] == purchase_id

    patched = await client.patch(
        f"/api/tuition-invoices/{invoice['id']}",
        json={
            "lines": [{
                "month": "2026-09",
                "course": "堂費",
                "fee": 140,
                "qty": 8,
                "purchase_id": purchase_id,
            }]
        },
        headers=_auth(admin_token),
    )
    assert patched.status_code == 200, patched.text
    assert patched.json()["lines"][0]["purchase_id"] == purchase_id
    assert float(patched.json()["total"]) == 1120

    async with TestSessionLocal() as session:
        purchase = (
            await session.execute(
                select(EnrollmentPurchase).where(EnrollmentPurchase.id == uuid.UUID(purchase_id))
            )
        ).scalar_one()
        assert purchase.billed_invoice_line_id == uuid.UUID(patched.json()["lines"][0]["id"])


@pytest.mark.asyncio
async def test_patch_rejects_line_edit_on_paid_invoice(
    client: AsyncClient, admin_token: str, sample_unit: dict, sample_location: dict
) -> None:
    created = await client.post(
        "/api/tuition-invoices/manual",
        json={
            "date": "2026-09-02",
            "location_id": sample_location["id"],
            "unit_id": sample_unit["id"],
            "lines": [{"month": "2026-09", "course": "私補", "fee": 100, "qty": 1}],
        },
        headers=_auth(admin_token),
    )
    invoice_id = created.json()["id"]
    paid = await client.post(
        "/api/tuition-receipts",
        json={
            "location_id": sample_location["id"],
            "unit_id": sample_unit["id"],
            "paid_by": "Cash",
            "receipt_no": "1001",
            "receipt_date": "2026-09-02",
            "invoice_ids": [invoice_id],
        },
        headers=_auth(admin_token),
    )
    assert paid.status_code == 201, paid.text

    patched = await client.patch(
        f"/api/tuition-invoices/{invoice_id}",
        json={"lines": [{"month": "2026-09", "course": "私補", "fee": 80, "qty": 1}]},
        headers=_auth(admin_token),
    )
    assert patched.status_code == 422

    no_change = await client.patch(
        f"/api/tuition-invoices/{invoice_id}",
        json={"invoice_no": "9999"},
        headers=_auth(admin_token),
    )
    assert no_change.status_code == 422


@pytest.mark.asyncio
async def test_patch_generated_invoice_keeps_enrollment_link(
    client: AsyncClient, admin_token: str, sample_unit: dict
) -> None:
    spu = await _create_spu(client, admin_token)
    sku = await _create_sku(client, admin_token, spu["id"])
    enrollment = await _enroll(
        client, admin_token, sample_unit["id"], sku["id"],
        start_date="2026-06-01", end_date="2026-06-30",
    )
    await _generate(client, admin_token, 2026, 6)
    invoices = await _june_invoices(client, admin_token)
    assert len(invoices) == 1
    line = invoices[0]["lines"][0]
    assert line["enrollment_id"] == enrollment["id"]
    assert line["sku_code"] != "manual"

    patched = await client.patch(
        f"/api/tuition-invoices/{invoices[0]['id']}",
        json={
            "lines": [{
                "id": line["id"],
                "month": line["month_label"] or "2026-06",
                "course": line["name_zh"],
                "fee": 750,
                "qty": 1,
            }]
        },
        headers=_auth(admin_token),
    )
    assert patched.status_code == 200, patched.text
    updated = patched.json()["lines"][0]
    assert updated["enrollment_id"] == enrollment["id"]
    assert updated["sku_id"] == sku["id"]
    assert updated["sku_code"] == sku["code"]
    assert updated["billing_unit"] == "monthly"
    assert float(updated["unit_price"]) == 750

    blocked = await client.delete(
        f"/api/course-enrollments/{enrollment['id']}",
        headers=_auth(admin_token),
    )
    assert blocked.status_code == 409, blocked.text


@pytest.mark.asyncio
async def test_delete_void_tuition_invoice_allows_generate_again(
    client: AsyncClient, admin_token: str, sample_unit: dict
) -> None:
    spu = await _create_spu(client, admin_token)
    sku = await _create_sku(client, admin_token, spu["id"])
    await _enroll(
        client, admin_token, sample_unit["id"], sku["id"],
        start_date="2026-06-01", end_date="2026-06-30",
    )
    await _generate(client, admin_token, 2026, 6)
    invoices = await _june_invoices(client, admin_token)
    invoice_id = invoices[0]["id"]

    voided = await client.patch(
        f"/api/tuition-invoices/{invoice_id}",
        json={"status": "void"},
        headers=_auth(admin_token),
    )
    assert voided.status_code == 200, voided.text

    deleted = await client.delete(
        f"/api/tuition-invoices/{invoice_id}",
        headers=_auth(admin_token),
    )
    assert deleted.status_code == 204, deleted.text

    again = await _generate(client, admin_token, 2026, 6)
    assert again["created"] == 1
    after = await _june_invoices(client, admin_token)
    assert len(after) == 1
    assert after[0]["status"] == "draft"


@pytest.mark.asyncio
async def test_delete_void_invoice_releases_number(
    client: AsyncClient, admin_token: str, sample_unit: dict, sample_location: dict
) -> None:
    created = await client.post(
        "/api/tuition-invoices/manual",
        json={
            "date": "2026-09-02",
            "location_id": sample_location["id"],
            "unit_id": sample_unit["id"],
            "invoice_no": "2683",
            "lines": [{"month": "2026-09", "course": "私補", "fee": 100, "qty": 1}],
        },
        headers=_auth(admin_token),
    )
    invoice_id = created.json()["id"]
    voided = await client.patch(
        f"/api/tuition-invoices/{invoice_id}",
        json={"status": "void"},
        headers=_auth(admin_token),
    )
    assert voided.status_code == 200, voided.text

    deleted = await client.delete(
        f"/api/tuition-invoices/{invoice_id}",
        headers=_auth(admin_token),
    )
    assert deleted.status_code == 204, deleted.text

    reused = await client.post(
        "/api/tuition-invoices/manual",
        json={
            "date": "2026-09-03",
            "location_id": sample_location["id"],
            "unit_id": sample_unit["id"],
            "invoice_no": "2683",
            "lines": [{"month": "2026-09", "course": "私補", "fee": 90, "qty": 1}],
        },
        headers=_auth(admin_token),
    )
    assert reused.status_code == 201, reused.text
    assert reused.json()["invoice_no"] == "2683"


@pytest.mark.asyncio
async def test_delete_rejects_issued_invoice(
    client: AsyncClient, admin_token: str, sample_unit: dict, sample_location: dict
) -> None:
    created = await client.post(
        "/api/tuition-invoices/manual",
        json={
            "date": "2026-09-02",
            "location_id": sample_location["id"],
            "unit_id": sample_unit["id"],
            "lines": [{"month": "2026-09", "course": "私補", "fee": 100, "qty": 1}],
        },
        headers=_auth(admin_token),
    )
    resp = await client.delete(
        f"/api/tuition-invoices/{created.json()['id']}",
        headers=_auth(admin_token),
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_manual_invoice_accepts_negative_fee(
    client: AsyncClient, admin_token: str, sample_unit: dict, sample_location: dict
) -> None:
    resp = await client.post(
        "/api/tuition-invoices/manual",
        json={
            "date": "2026-09-02",
            "location_id": sample_location["id"],
            "unit_id": sample_unit["id"],
            "lines": [{"month": "2026-09", "course": "Credit note", "fee": -200, "qty": 1}],
        },
        headers=_auth(admin_token),
    )
    assert resp.status_code == 201, resp.text
    assert float(resp.json()["total"]) == -200


@pytest.mark.asyncio
async def test_manual_invoice_accepts_negative_qty(
    client: AsyncClient, admin_token: str, sample_unit: dict, sample_location: dict
) -> None:
    resp = await client.post(
        "/api/tuition-invoices/manual",
        json={
            "date": "2026-09-02",
            "location_id": sample_location["id"],
            "unit_id": sample_unit["id"],
            "lines": [{"month": "2026-09", "course": "Credit note", "fee": 200, "qty": -1}],
        },
        headers=_auth(admin_token),
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert float(body["total"]) == -200
    assert float(body["lines"][0]["unit_price"]) == 200
    assert float(body["lines"][0]["quantity"]) == -1


@pytest.mark.asyncio
async def test_manual_invoice_saves_payable_names(
    client: AsyncClient, admin_token: str, sample_unit: dict, sample_location: dict
) -> None:
    created = await client.post(
        "/api/tuition-invoices/manual",
        json={
            "date": "2026-09-02",
            "location_id": sample_location["id"],
            "unit_id": sample_unit["id"],
            "payable_to_name": "TANG WING YIN",
            "payee_name": "Testing",
            "lines": [{"month": "2026-09", "course": "Credit note", "fee": -200, "qty": 1}],
        },
        headers=_auth(admin_token),
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["payable_to_name"] == "TANG WING YIN"
    assert body["payee_name"] == "Testing"

    updated = await client.patch(
        f"/api/tuition-invoices/{body['id']}",
        json={"payable_to_name": "CHAN TAI MAN", "payee_name": "Ada"},
        headers=_auth(admin_token),
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["payable_to_name"] == "CHAN TAI MAN"
    assert updated.json()["payee_name"] == "Ada"


@pytest.mark.asyncio
async def test_credit_note_auto_assigns_rf_number(
    client: AsyncClient, admin_token: str, sample_unit: dict, sample_location: dict
) -> None:
    peeked = await client.get(
        f"/api/tuition-invoices/next-no?location_id={sample_location['id']}&series=credit",
        headers=_auth(admin_token),
    )
    assert peeked.status_code == 200, peeked.text
    assert peeked.json()["invoice_no"] == "RF0001"
    assert peeked.json()["next_no"] == 1

    first = await client.post(
        "/api/tuition-invoices/manual",
        json={
            "date": "2026-09-02",
            "location_id": sample_location["id"],
            "unit_id": sample_unit["id"],
            "lines": [{"month": "2026-09", "course": "Credit note", "fee": -200, "qty": 1}],
        },
        headers=_auth(admin_token),
    )
    assert first.status_code == 201, first.text
    assert first.json()["invoice_no"] == "RF0001"

    second = await client.post(
        "/api/tuition-invoices/manual",
        json={
            "date": "2026-09-03",
            "location_id": sample_location["id"],
            "unit_id": sample_unit["id"],
            "lines": [{"month": "2026-09", "course": "Credit note", "fee": -100, "qty": 1}],
        },
        headers=_auth(admin_token),
    )
    assert second.status_code == 201, second.text
    assert second.json()["invoice_no"] == "RF0002"

    invoice = await client.post(
        "/api/tuition-invoices/manual",
        json={
            "date": "2026-09-04",
            "location_id": sample_location["id"],
            "unit_id": sample_unit["id"],
            "lines": [{"month": "2026-09", "course": "Tuition", "fee": 800, "qty": 1}],
        },
        headers=_auth(admin_token),
    )
    assert invoice.status_code == 201, invoice.text
    assert invoice.json()["invoice_no"] != "RF0003"
    assert invoice.json()["invoice_no"].isdigit()


@pytest.mark.asyncio
async def test_manual_invoice_rejects_negative_fee_on_purchase(
    client: AsyncClient, admin_token: str, sample_unit: dict, sample_location: dict
) -> None:
    spu = await _create_spu(client, admin_token)
    sku = await _create_sku(client, admin_token, spu["id"], billing_unit="per_session", price=150)
    enrollment = await _enroll(
        client, admin_token, sample_unit["id"], sku["id"],
        start_date="2026-06-01", purchased_quantity=8,
    )
    purchase_id = enrollment["purchases"][0]["id"]
    resp = await client.post(
        "/api/tuition-invoices/manual",
        json={
            "date": "2026-09-02",
            "location_id": sample_location["id"],
            "unit_id": sample_unit["id"],
            "lines": [{
                "month": "2026-09",
                "course": "堂費",
                "fee": -150,
                "qty": 8,
                "purchase_id": purchase_id,
            }],
        },
        headers=_auth(admin_token),
    )
    assert resp.status_code == 422


async def _manual_invoice(
    client: AsyncClient, admin_token: str, location_id: str, *, date: str, months: list[str],
    fee: float = 190, period: str | None = None,
) -> dict:
    payload: dict = {
        "date": date,
        "location_id": location_id,
        "manual_student_name": "Walk-in",
        "lines": [{"month": m, "course": "中文", "fee": fee, "qty": 1} for m in months],
    }
    if period is not None:
        payload["period"] = period
    resp = await client.post("/api/tuition-invoices/manual", json=payload, headers=_auth(admin_token))
    assert resp.status_code == 201, resp.text
    return resp.json()


async def _month_invoice_ids(client: AsyncClient, admin_token: str, year: int, month: int) -> set[str]:
    resp = await client.get(
        "/api/tuition-invoices",
        params={"year": year, "month": month},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200, resp.text
    return {row["id"] for row in resp.json()}


@pytest.mark.asyncio
async def test_manual_invoice_opened_early_belongs_to_line_month(
    client: AsyncClient, admin_token: str, sample_location: dict
) -> None:
    invoice = await _manual_invoice(
        client, admin_token, sample_location["id"], date="2026-09-30", months=["Oct-26", "Oct-26"],
    )
    assert invoice["issue_date"] == "2026-09-30"
    assert invoice["period_start"] == "2026-10-01"
    assert invoice["period_end"] == "2026-10-31"
    assert invoice["id"] in await _month_invoice_ids(client, admin_token, 2026, 10)
    assert invoice["id"] not in await _month_invoice_ids(client, admin_token, 2026, 9)


@pytest.mark.asyncio
async def test_manual_invoice_period_uses_latest_line_month(
    client: AsyncClient, admin_token: str, sample_location: dict
) -> None:
    invoice = await _manual_invoice(
        client, admin_token, sample_location["id"], date="2026-09-30", months=["Sept-26", "2026-10"],
    )
    assert invoice["period_start"] == "2026-10-01"


@pytest.mark.asyncio
async def test_manual_invoice_explicit_period_wins(
    client: AsyncClient, admin_token: str, sample_location: dict
) -> None:
    invoice = await _manual_invoice(
        client, admin_token, sample_location["id"], date="2026-09-30", months=["Oct-26"], period="2026-11",
    )
    assert invoice["period_start"] == "2026-11-01"
    assert invoice["period_end"] == "2026-11-30"


@pytest.mark.asyncio
async def test_manual_invoice_without_month_labels_uses_date_month(
    client: AsyncClient, admin_token: str, sample_location: dict
) -> None:
    invoice = await _manual_invoice(
        client, admin_token, sample_location["id"], date="2026-09-15", months=[""],
    )
    assert invoice["period_start"] == "2026-09-01"
    assert invoice["period_end"] == "2026-09-30"


@pytest.mark.asyncio
async def test_credit_note_period_stays_on_date(
    client: AsyncClient, admin_token: str, sample_location: dict
) -> None:
    credit = await _manual_invoice(
        client, admin_token, sample_location["id"], date="2026-09-30", months=["Oct-26"], fee=-190,
        period="2026-10",
    )
    assert credit["issue_date"] == "2026-09-30"
    assert credit["period_start"] == "2026-09-30"
    assert credit["period_end"] == "2026-09-30"


@pytest.mark.asyncio
async def test_patch_manual_invoice_period_moves_month(
    client: AsyncClient, admin_token: str, sample_location: dict
) -> None:
    invoice = await _manual_invoice(
        client, admin_token, sample_location["id"], date="2026-09-30", months=["Sept-26"],
    )
    assert invoice["period_start"] == "2026-09-01"
    resp = await client.patch(
        f"/api/tuition-invoices/{invoice['id']}",
        json={"period": "2026-10"},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["period_start"] == "2026-10-01"
    assert body["period_end"] == "2026-10-31"
    assert body["issue_date"] == "2026-09-30"


@pytest.mark.asyncio
async def test_patch_manual_invoice_date(
    client: AsyncClient, admin_token: str, sample_location: dict
) -> None:
    invoice = await _manual_invoice(
        client, admin_token, sample_location["id"], date="2026-09-30", months=["Sept-26"],
    )
    resp = await client.patch(
        f"/api/tuition-invoices/{invoice['id']}",
        json={"date": "2026-12-10"},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["issue_date"] == "2026-12-10"
    assert body["period_start"] == "2026-09-01"


@pytest.mark.asyncio
async def test_patch_annual_return_deadline_is_separate_from_issue_date(
    client: AsyncClient, admin_token: str, sample_location: dict
) -> None:
    invoice = await _manual_invoice(
        client, admin_token, sample_location["id"], date="2026-09-30", months=["Sept-26"],
    )
    resp = await client.patch(
        f"/api/tuition-invoices/{invoice['id']}",
        json={"annual_return_deadline": "2026-11-16"},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["annual_return_deadline"] == "2026-11-16"
    assert body["issue_date"] == "2026-09-30"
    cleared = await client.patch(
        f"/api/tuition-invoices/{invoice['id']}",
        json={"annual_return_deadline": None},
        headers=_auth(admin_token),
    )
    assert cleared.status_code == 200, cleared.text
    assert cleared.json()["annual_return_deadline"] is None


@pytest.mark.asyncio
async def test_patch_credit_note_date_moves_its_day(
    client: AsyncClient, admin_token: str, sample_location: dict
) -> None:
    credit = await _manual_invoice(
        client, admin_token, sample_location["id"], date="2026-09-30", months=["Oct-26"], fee=-190,
    )
    resp = await client.patch(
        f"/api/tuition-invoices/{credit['id']}",
        json={"date": "2026-12-10"},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["issue_date"] == "2026-12-10"
    assert body["period_start"] == "2026-12-10"
    assert body["period_end"] == "2026-12-10"


@pytest.mark.asyncio
async def test_patch_period_rejected_for_credit_note(
    client: AsyncClient, admin_token: str, sample_location: dict
) -> None:
    credit = await _manual_invoice(
        client, admin_token, sample_location["id"], date="2026-09-30", months=["Oct-26"], fee=-190,
    )
    resp = await client.patch(
        f"/api/tuition-invoices/{credit['id']}",
        json={"period": "2026-10"},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_manual_invoice_rejects_bad_period(
    client: AsyncClient, admin_token: str, sample_location: dict
) -> None:
    resp = await client.post(
        "/api/tuition-invoices/manual",
        json={
            "date": "2026-09-30",
            "location_id": sample_location["id"],
            "manual_student_name": "Walk-in",
            "period": "2026-13",
            "lines": [{"month": "Oct-26", "course": "中文", "fee": 190, "qty": 1}],
        },
        headers=_auth(admin_token),
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_manual_invoice_rejects_yyyymm_number_on_aqua(
    client: AsyncClient, admin_token: str, sample_location: dict
) -> None:
    resp = await client.post(
        "/api/tuition-invoices/manual",
        json={
            "date": "2026-11-01",
            "location_id": sample_location["id"],
            "manual_student_name": "Walk-in",
            "invoice_no": "202611001",
            "lines": [{"month": "2026-11", "course": "服務費", "fee": 100, "qty": 1}],
        },
        headers=_auth(admin_token),
    )
    assert resp.status_code == 422
    assert "999999" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_manual_invoice_accepts_yyyymm_number_on_cpa(
    client: AsyncClient, admin_token: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "APP_BRAND", "cpa")
    location = (
        await client.post(
            "/api/locations",
            json={"name_en": f"CPA {uuid.uuid4().hex[:6]}"},
            headers=_auth(admin_token),
        )
    ).json()
    resp = await client.post(
        "/api/tuition-invoices/manual",
        json={
            "date": "2026-11-01",
            "location_id": location["id"],
            "manual_student_name": "每運宏",
            "invoice_no": "202611001",
            "lines": [{"month": "2026-11", "course": "服務費", "fee": 100, "qty": 1}],
        },
        headers=_auth(admin_token),
    )
    assert resp.status_code == 201, resp.text
    assert resp.json()["invoice_no"] == "202611001"

    peeked = await client.get(
        f"/api/tuition-invoices/next-no?location_id={location['id']}",
        headers=_auth(admin_token),
    )
    assert peeked.status_code == 200, peeked.text
    assert peeked.json()["invoice_no"] == "202611002"


@pytest.mark.asyncio
async def test_manual_invoice_currency_and_top_notes(
    client: AsyncClient, admin_token: str, sample_location: dict
) -> None:
    def payload(**extra: object) -> dict:
        return {
            "date": "2026-06-10",
            "location_id": sample_location["id"],
            "manual_student_name": "Walk In",
            "lines": [{"month": "Jun-26", "course": "Math", "fee": 500, "qty": 1}],
            **extra,
        }

    resp = await client.post(
        "/api/tuition-invoices/manual",
        json=payload(currency="USD", top_notes="Remark 1", notes="Remark 2"),
        headers=_auth(admin_token),
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["currency"] == "USD"
    assert body["top_notes"] == "Remark 1"
    assert body["notes"] == "Remark 2"

    resp = await client.patch(
        f"/api/tuition-invoices/{body['id']}",
        json={"currency": "EUR", "top_notes": "Changed"},
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["currency"] == "EUR"
    assert resp.json()["top_notes"] == "Changed"

    resp = await client.post(
        "/api/tuition-invoices/manual", json=payload(), headers=_auth(admin_token)
    )
    assert resp.status_code == 201, resp.text
    assert resp.json()["currency"] == "HKD"
    assert resp.json()["top_notes"] is None

    resp = await client.post(
        "/api/tuition-invoices/manual",
        json=payload(currency="XXX"),
        headers=_auth(admin_token),
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_list_invoices_date_range_uses_issue_date_or_period_start(
    client: AsyncClient, admin_token: str, sample_unit: dict, sample_location: dict
) -> None:
    spu = await _create_spu(client, admin_token, sample_location["id"])
    sku = await _create_sku(client, admin_token, spu["id"])
    await _enroll(
        client,
        admin_token,
        sample_unit["id"],
        sku["id"],
        start_date="2026-06-01",
        end_date="2026-06-30",
    )
    generated = await client.post(
        "/api/tuition-invoices/generate?year=2026&month=6",
        headers=_auth(admin_token),
    )
    assert generated.status_code == 200, generated.text
    june_listed = await client.get(
        "/api/tuition-invoices?year=2026&month=6",
        headers=_auth(admin_token),
    )
    june_id = june_listed.json()[0]["id"]
    assert june_listed.json()[0]["issue_date"] is None

    mid = await client.post(
        "/api/tuition-invoices/manual",
        json={
            "date": "2026-06-15",
            "period": "2026-06",
            "location_id": sample_location["id"],
            "unit_id": sample_unit["id"],
            "lines": [{"month": "2026-06", "course": "Mid June", "fee": 200, "qty": 1}],
        },
        headers=_auth(admin_token),
    )
    assert mid.status_code == 201, mid.text
    mid_id = mid.json()["id"]

    listed = await client.get(
        "/api/tuition-invoices?date_from=2026-06-10&date_to=2026-06-20",
        headers=_auth(admin_token),
    )
    assert listed.status_code == 200, listed.text
    ids = {row["id"] for row in listed.json()}
    assert mid_id in ids
    assert june_id not in ids

    missing = await client.get(
        "/api/tuition-invoices?date_from=2026-06-10",
        headers=_auth(admin_token),
    )
    assert missing.status_code == 422


@pytest.mark.asyncio
async def test_credit_note_links_original_invoice_without_changing_it(
    client: AsyncClient, admin_token: str, sample_unit: dict, sample_location: dict
) -> None:
    original = await client.post(
        "/api/tuition-invoices/manual",
        json={
            "date": "2026-06-10",
            "period": "2026-06",
            "location_id": sample_location["id"],
            "unit_id": sample_unit["id"],
            "lines": [{"month": "2026-06", "course": "Audit", "fee": 1000, "qty": 1}],
        },
        headers=_auth(admin_token),
    )
    assert original.status_code == 201, original.text
    source = original.json()

    credit = await client.post(
        "/api/tuition-invoices/manual",
        json={
            "date": "2026-06-20",
            "location_id": sample_location["id"],
            "unit_id": sample_unit["id"],
            "source_invoice_id": source["id"],
            "lines": [{"month": "2026-06", "course": "Audit", "fee": -200, "qty": 1}],
        },
        headers=_auth(admin_token),
    )
    assert credit.status_code == 201, credit.text
    note = credit.json()
    assert note["source_invoice_id"] == source["id"]
    assert note["source_invoice_no"] == source["invoice_no"]
    assert float(note["total"]) == -200

    fetched = await client.get(f"/api/tuition-invoices/{source['id']}", headers=_auth(admin_token))
    assert fetched.status_code == 200, fetched.text
    body = fetched.json()
    assert float(body["total"]) == 1000
    assert body["status"] == "issued"
    assert body["linked_credit_notes"] == [{"id": note["id"], "invoice_no": note["invoice_no"]}]

    other = await client.post(
        "/api/units",
        json={
            "code": f"STU-{uuid.uuid4().hex[:6]}",
            "full_name": "Other Client",
            "unit_type": "student",
            "registered_location_id": sample_location["id"],
            "scan_location_ids": [sample_location["id"]],
        },
        headers=_auth(admin_token),
    )
    assert other.status_code == 201, other.text
    mismatch = await client.post(
        "/api/tuition-invoices/manual",
        json={
            "date": "2026-06-21",
            "location_id": sample_location["id"],
            "unit_id": other.json()["id"],
            "source_invoice_id": source["id"],
            "lines": [{"month": "2026-06", "course": "Audit", "fee": -50, "qty": 1}],
        },
        headers=_auth(admin_token),
    )
    assert mismatch.status_code == 422
