import os

# CI/deploy hosts may set ENV=production; tests need development defaults on import.
os.environ["ENV"] = "development"
os.environ["LOGIN_RATE_LIMIT"] = "100/minute"
os.environ["SCAN_RATE_LIMIT"] = "200/minute"

import uuid
from typing import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.database import Base, get_db
from app.limiter import limiter
import app.models  # noqa: F401 — register all tables on Base.metadata
from app.main import app as fastapi_app
from app.models.user import User
from app.services.auth import hash_password

TEST_DB_URL = "sqlite+aiosqlite:///./test.db"

engine = create_async_engine(TEST_DB_URL, echo=False)
TestSessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


@event.listens_for(engine.sync_engine, "connect")
def _set_sqlite_pragma(dbapi_conn, _):
    """Enable FK enforcement in SQLite."""
    cursor = dbapi_conn.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


@pytest_asyncio.fixture(autouse=True)
async def setup_db():
    limiter.reset()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with engine.connect() as conn:
        await conn.exec_driver_sql("PRAGMA foreign_keys=OFF")
        await conn.run_sync(Base.metadata.drop_all)
        await conn.commit()
        await conn.exec_driver_sql("PRAGMA foreign_keys=ON")


async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
    async with TestSessionLocal() as session:
        yield session


fastapi_app.dependency_overrides[get_db] = override_get_db


@pytest.fixture(autouse=True)
def enable_inventory():
    """Inventory module is feature-flagged off by default; tests exercise it."""
    from app.config import settings

    prev = settings.INVENTORY_ENABLED
    settings.INVENTORY_ENABLED = True
    try:
        yield
    finally:
        settings.INVENTORY_ENABLED = prev


@pytest.fixture(autouse=True)
def enable_job_management():
    """Job Management is feature-flagged off by default; tests exercise it."""
    from app.config import settings

    prev = settings.JOB_MANAGEMENT_ENABLED
    settings.JOB_MANAGEMENT_ENABLED = True
    try:
        yield
    finally:
        settings.JOB_MANAGEMENT_ENABLED = prev


@pytest_asyncio.fixture
async def client():
    transport = ASGITransport(app=fastapi_app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


async def _insert_test_user(
    *,
    username: str,
    email: str,
    password: str = "admin123",
    role: str = "admin",
    full_name: str = "Test Admin",
    is_active: bool = True,
) -> None:
    async with TestSessionLocal() as session:
        session.add(
            User(
                username=username,
                email=email,
                hashed_password=hash_password(password),
                full_name=full_name,
                role=role,
                is_active=is_active,
            )
        )
        await session.commit()


@pytest_asyncio.fixture
async def admin_token(client: AsyncClient) -> str:
    uname = f"admin_{uuid.uuid4().hex[:8]}"
    await _insert_test_user(username=uname, email=f"{uname}@test.com")
    resp = await client.post("/api/auth/login", json={"username": uname, "password": "admin123"})
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


async def mirror_warehouse(location: dict) -> None:
    """Insert an inventory warehouse that reuses a centre id.

    Inventory tests still pass ``sample_location['id']`` as the warehouse id.
    Migration 052 does the same for existing stock, so document numbers and
    foreign keys keep working without rewriting every fixture call.
    """
    from app.models.inventory import InventoryWarehouse

    loc_id = location["id"] if isinstance(location["id"], uuid.UUID) else uuid.UUID(str(location["id"]))
    raw_code = (location.get("code") or str(loc_id).replace("-", "")[:8]).strip()
    code = raw_code[:20] or str(loc_id).replace("-", "")[:8]
    async with TestSessionLocal() as session:
        if await session.get(InventoryWarehouse, loc_id):
            return
        session.add(
            InventoryWarehouse(
                id=loc_id,
                code=code,
                name_zh=location.get("name_zh") or location.get("name_en") or "Warehouse",
                name_en=location.get("name_en"),
                address=location.get("address"),
                phone=location.get("phone"),
                location_id=loc_id,
                is_active=bool(location.get("is_active", True)),
            )
        )
        await session.commit()


@pytest_asyncio.fixture
async def sample_location(client: AsyncClient, admin_token: str) -> dict:
    resp = await client.post(
        "/api/locations",
        json={"name_en": "Test Branch A", "name_zh": "測試分店 A"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 201
    location = resp.json()
    await mirror_warehouse(location)
    return location


@pytest_asyncio.fixture
async def sample_location_b(client: AsyncClient, admin_token: str) -> dict:
    resp = await client.post(
        "/api/locations",
        json={"name_en": "Test Branch B", "name_zh": "測試分店 B"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 201
    location = resp.json()
    await mirror_warehouse(location)
    return location


@pytest_asyncio.fixture
async def sample_unit(client: AsyncClient, admin_token: str, sample_location: dict) -> dict:
    """Create a sample unit and return its data."""
    code = f"STU-{uuid.uuid4().hex[:6]}"
    resp = await client.post(
        "/api/units",
        json={
            "code": code,
            "full_name": "Test Student",
            "unit_type": "student",
            "registered_location_id": sample_location["id"],
            "scan_location_ids": [sample_location["id"]],
        },
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 201
    return resp.json()


def scan_body(qr_token: str, unit: dict, **extra) -> dict:
    """Build scan JSON with a whitelisted location_id."""
    location_id = extra.pop("location_id", unit["scan_location_ids"][0])
    return {"qr_token": qr_token, "location_id": location_id, **extra}
