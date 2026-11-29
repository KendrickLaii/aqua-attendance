"""HttpOnly auth cookies for the web app. Mobile still uses JSON body tokens."""

from fastapi import Request, Response

from app.config import settings

ACCESS_COOKIE = "attendance_access"
REFRESH_COOKIE = "attendance_refresh"
STAFF_SHIFT_COOKIE = "staff_shift_access"
STAFF_SHIFT_COOKIE_MAX_AGE = 12 * 60 * 60
_COOKIE_PATH = "/api"


def request_is_https(request: Request) -> bool:
    """Secure cookies are dropped by browsers on plain HTTP.

    Production hosts here are often HTTP. Trust the request the browser made,
    including the scheme Caddy forwards, not the ENV name.
    """
    if request.url.scheme == "https":
        return True
    forwarded = request.headers.get("x-forwarded-proto", "")
    return forwarded.split(",")[0].strip().lower() == "https"


def set_auth_cookies(response: Response, tokens: dict, *, request: Request) -> None:
    secure = request_is_https(request)
    response.set_cookie(
        key=ACCESS_COOKIE,
        value=tokens["access_token"],
        httponly=True,
        secure=secure,
        samesite="lax",
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path=_COOKIE_PATH,
    )
    response.set_cookie(
        key=REFRESH_COOKIE,
        value=tokens["refresh_token"],
        httponly=True,
        secure=secure,
        samesite="lax",
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        path=_COOKIE_PATH,
    )


def clear_auth_cookies(response: Response, *, request: Request) -> None:
    secure = request_is_https(request)
    response.delete_cookie(ACCESS_COOKIE, path=_COOKIE_PATH, secure=secure, httponly=True, samesite="lax")
    response.delete_cookie(REFRESH_COOKIE, path=_COOKIE_PATH, secure=secure, httponly=True, samesite="lax")


def set_staff_shift_cookie(response: Response, token: str, *, request: Request) -> None:
    response.set_cookie(
        key=STAFF_SHIFT_COOKIE,
        value=token,
        httponly=True,
        secure=request_is_https(request),
        samesite="lax",
        max_age=STAFF_SHIFT_COOKIE_MAX_AGE,
        path=_COOKIE_PATH,
    )


def clear_staff_shift_cookie(response: Response, *, request: Request) -> None:
    response.delete_cookie(
        STAFF_SHIFT_COOKIE,
        path=_COOKIE_PATH,
        secure=request_is_https(request),
        httponly=True,
        samesite="lax",
    )
