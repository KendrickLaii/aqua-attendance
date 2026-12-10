import uuid
from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, Numeric, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

ENTITY_CATEGORIES = ("pie", "non_pie")
JOB_STATUSES = ("active", "closed")


class Job(Base):
    """An audit engagement for one Client, run by one Team (CPA Job Management)."""

    __tablename__ = "jobs"
    __table_args__ = (UniqueConstraint("location_id", "code", name="uq_jobs_location_code"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    location_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("locations.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    client_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("units.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    code: Mapped[str] = mapped_column(String(50), nullable=False)
    engagement: Mapped[str] = mapped_column(String(255), nullable=False)
    entity_category: Mapped[str] = mapped_column(String(20), nullable=False, default="non_pie")
    stock_code: Mapped[str | None] = mapped_column(String(50), nullable=True)
    year_end: Mapped[str | None] = mapped_column(String(20), nullable=True)
    partner_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("units.id", ondelete="SET NULL"), nullable=True)
    eqr_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("units.id", ondelete="SET NULL"), nullable=True)
    manager_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("units.id", ondelete="SET NULL"), nullable=True)
    budget_hours: Mapped[Decimal | None] = mapped_column(Numeric(8, 2), nullable=True)
    report_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active", index=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    location = relationship("Location", lazy="raise")
    client = relationship("Unit", foreign_keys=[client_id], lazy="raise")
    partner = relationship("Unit", foreign_keys=[partner_id], lazy="raise")
    eqr = relationship("Unit", foreign_keys=[eqr_id], lazy="raise")
    manager = relationship("Unit", foreign_keys=[manager_id], lazy="raise")
