"""Shared rate limiter instance for FastAPI endpoints.

Uses a Redis storage backend when ``REDIS_URL`` is configured so limits are
counted correctly across multiple API replicas. Without it, slowapi falls back
to in-memory storage which only counts within a single process.
"""

from fastapi import HTTPException, status
from limits import parse
from slowapi import Limiter
from slowapi.util import get_remote_address

from app.config import settings

_limiter_kwargs: dict = {"key_func": get_remote_address}
if settings.REDIS_URL:
    _limiter_kwargs["storage_uri"] = settings.REDIS_URL

limiter = Limiter(**_limiter_kwargs)


def hit_account_limit(scope: str, account: str, limit: str) -> None:
    """Count one attempt against an account.

    Behind the reverse proxy, and inside one office, every colleague shares an
    address, so sign-in limits are counted per account.
    """
    if not limiter.limiter.hit(parse(limit), scope, account.lower()):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many attempts. Wait a minute and try again.",
        )
