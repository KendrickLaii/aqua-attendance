"""Serialize month Generate runs (summaries, payroll, tuition invoices).

Each Generate is select-then-upsert, so two admins pressing it at the same
time race on the same rows. A transaction-scoped Postgres advisory lock lets
only one run per kind proceed; the loser gets 409 instead of a 500. The lock
is released when the Generate transaction commits or rolls back.
"""

from fastapi import HTTPException, status
from sqlalchemy import text

GENERATE_LOCK_KEYS = {
    "summaries": 727411,
    "payroll": 727412,
    "tuition": 727413,
}


async def acquire_generate_lock(db, kind: str) -> None:
    if db.get_bind().dialect.name != "postgresql":
        return
    acquired = (
        await db.execute(
            text("SELECT pg_try_advisory_xact_lock(:k)"), {"k": GENERATE_LOCK_KEYS[kind]}
        )
    ).scalar()
    if not acquired:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Another Generate is already running. Try again in a moment.",
        )
