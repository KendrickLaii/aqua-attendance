import uuid

import pytest
from httpx import AsyncClient

from tests.conftest import _insert_test_user


@pytest.mark.asyncio
async def test_public_register_disabled(client: AsyncClient):
    resp = await client.post("/api/auth/register", json={
        "username": "hacker",
        "email": "hacker@test.com",
        "password": "testpass123",
        "full_name": "Hacker",
        "role": "superadmin",
    })
    assert resp.status_code == 403
    assert "disabled" in resp.json()["detail"].lower()


@pytest.mark.asyncio
async def test_login_and_me(client: AsyncClient):
    uname = f"user_{uuid.uuid4().hex[:8]}"
    await _insert_test_user(
        username=uname,
        email=f"{uname}@test.com",
        password="testpass123",
        full_name="Test User",
    )

    resp = await client.post("/api/auth/login", json={"username": uname, "password": "testpass123"})
    assert resp.status_code == 200
    tokens = resp.json()
    assert "access_token" in tokens
    assert "refresh_token" in tokens

    resp = await client.get("/api/auth/me", headers={"Authorization": f"Bearer {tokens['access_token']}"})
    assert resp.status_code == 200
    assert resp.json()["username"] == uname

    assert client.cookies.get("attendance_refresh")
    assert client.cookies.get("attendance_access")


@pytest.mark.asyncio
async def test_refresh_accepts_http_only_cookie(client: AsyncClient):
    uname = f"user_{uuid.uuid4().hex[:8]}"
    await _insert_test_user(username=uname, email=f"{uname}@test.com", password="testpass123")
    login = await client.post("/api/auth/login", json={"username": uname, "password": "testpass123"})
    assert login.status_code == 200

    refreshed = await client.post("/api/auth/refresh", json={})
    assert refreshed.status_code == 200
    assert "access_token" in refreshed.json()

    me = await client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json()["username"] == uname


@pytest.mark.asyncio
async def test_disabled_account_cannot_use_office_login(client: AsyncClient):
    uname = f"user_{uuid.uuid4().hex[:8]}"
    await _insert_test_user(
        username=uname,
        email=f"{uname}@test.com",
        password="testpass123",
        is_active=False,
    )

    resp = await client.post("/api/auth/login", json={"username": uname, "password": "testpass123"})
    assert resp.status_code == 403
    assert resp.json()["detail"] == "Account disabled"


@pytest.mark.asyncio
async def test_login_username_case_insensitive(client: AsyncClient):
    uname = f"user_{uuid.uuid4().hex[:8]}"
    await _insert_test_user(username=uname, email=f"{uname}@test.com", password="testpass123")

    resp = await client.post(
        "/api/auth/login",
        json={"username": uname.upper(), "password": "testpass123"},
    )
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_change_own_password(client: AsyncClient):
    uname = f"user_{uuid.uuid4().hex[:8]}"
    await _insert_test_user(username=uname, email=f"{uname}@test.com", password="testpass123", role="user")
    login = await client.post("/api/auth/login", json={"username": uname, "password": "testpass123"})
    assert login.status_code == 200
    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    wrong = await client.post(
        "/api/auth/change-password",
        json={"current_password": "nope", "new_password": "newpass123"},
        headers=headers,
    )
    assert wrong.status_code == 400

    short = await client.post(
        "/api/auth/change-password",
        json={"current_password": "testpass123", "new_password": "123"},
        headers=headers,
    )
    assert short.status_code == 422

    too_long = await client.post(
        "/api/auth/change-password",
        json={"current_password": "testpass123", "new_password": "密" * 25},
        headers=headers,
    )
    assert too_long.status_code == 422

    ok = await client.post(
        "/api/auth/change-password",
        json={"current_password": "testpass123", "new_password": "newpass123"},
        headers=headers,
    )
    assert ok.status_code == 204

    old = await client.post("/api/auth/login", json={"username": uname, "password": "testpass123"})
    assert old.status_code == 401
    new = await client.post("/api/auth/login", json={"username": uname, "password": "newpass123"})
    assert new.status_code == 200


@pytest.mark.asyncio
async def test_login_wrong_password(client: AsyncClient):
    uname = f"user_{uuid.uuid4().hex[:8]}"
    await _insert_test_user(username=uname, email=f"{uname}@test.com", password="testpass123")
    resp = await client.post("/api/auth/login", json={"username": uname, "password": "wrong"})
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_create_user_email_case_insensitive_duplicate(
    client: AsyncClient,
) -> None:
    base = uuid.uuid4().hex[:8]
    await _insert_test_user(
        username=f"existing_{base}",
        email=f"Owner@{base}.test.com",
        password="testpass123",
    )
    sa = f"sa_{uuid.uuid4().hex[:8]}"
    await _insert_test_user(username=sa, email=f"{sa}@test.com", password="testpass123", role="superadmin")
    login = await client.post("/api/auth/login", json={"username": sa, "password": "testpass123"})
    resp = await client.post(
        "/api/users",
        json={
            "username": f"new_{base}",
            "email": f"owner@{base}.test.com",
            "password": "testpass123",
            "full_name": "Duplicate Email",
            "role": "admin",
        },
        headers={"Authorization": f"Bearer {login.json()['access_token']}"},
    )
    assert resp.status_code == 409
    assert "email" in resp.json()["detail"].lower()


@pytest.mark.asyncio
async def test_create_user_email_stored_lowercase(client: AsyncClient) -> None:
    base = uuid.uuid4().hex[:8]
    sa = f"sa_{uuid.uuid4().hex[:8]}"
    await _insert_test_user(username=sa, email=f"{sa}@test.com", password="testpass123", role="superadmin")
    login = await client.post("/api/auth/login", json={"username": sa, "password": "testpass123"})
    resp = await client.post(
        "/api/users",
        json={
            "username": f"user_{base}",
            "email": f"MixedCase@{base}.Test.COM",
            "password": "testpass123",
            "full_name": "Mixed Case",
            "role": "admin",
        },
        headers={"Authorization": f"Bearer {login.json()['access_token']}"},
    )
    assert resp.status_code == 201
    assert resp.json()["email"] == f"mixedcase@{base}.test.com"


def _refresh_set_cookie(response) -> str:
    cookies = response.headers.get_list("set-cookie")
    return next(cookie for cookie in cookies if cookie.startswith("attendance_refresh="))


@pytest.mark.asyncio
async def test_refresh_cookie_is_secure_only_on_https(client: AsyncClient, monkeypatch: pytest.MonkeyPatch):
    from app.config import settings

    monkeypatch.setattr(settings, "ENV", "production")
    uname = f"user_{uuid.uuid4().hex[:8]}"
    await _insert_test_user(username=uname, email=f"{uname}@test.com", password="testpass123")

    http_login = await client.post("/api/auth/login", json={"username": uname, "password": "testpass123"})
    assert http_login.status_code == 200
    http_cookie = _refresh_set_cookie(http_login)
    assert "HttpOnly" in http_cookie
    assert "Secure" not in http_cookie

    https_login = await client.post(
        "/api/auth/login",
        json={"username": uname, "password": "testpass123"},
        headers={"x-forwarded-proto": "https"},
    )
    assert https_login.status_code == 200
    assert "Secure" in _refresh_set_cookie(https_login)


@pytest.mark.asyncio
async def test_refresh_token(client: AsyncClient):
    uname = f"user_{uuid.uuid4().hex[:8]}"
    await _insert_test_user(username=uname, email=f"{uname}@test.com", password="testpass123")
    login_resp = await client.post("/api/auth/login", json={"username": uname, "password": "testpass123"})
    tokens = login_resp.json()
    resp = await client.post("/api/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert resp.status_code == 200
    assert "access_token" in resp.json()
