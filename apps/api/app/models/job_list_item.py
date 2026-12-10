import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, UniqueConstraint, Uuid, false, true
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base

LIST_KEYS = ("grade", "role", "category", "phase", "location", "hr_status", "activity")


class JobListItem(Base):
    """Dropdown values for Job Management, shared by every team.

    Rows with a system_key drive timesheet rules and dashboards, so they can be
    renamed but not deleted or deactivated.
    """

    __tablename__ = "job_list_items"
    __table_args__ = (
        UniqueConstraint("list_key", "label", name="uq_job_list_items_list_label"),
        UniqueConstraint("list_key", "system_key", name="uq_job_list_items_list_system_key"),
        UniqueConstraint("list_key", "code", name="uq_job_list_items_list_code"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    list_key: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    label: Mapped[str] = mapped_column(String(120), nullable=False)
    # Short code shown on timesheets; required for activities (e.g. NC-CPD, LV-OTL).
    code: Mapped[str | None] = mapped_column(String(30), nullable=True)
    system_key: Mapped[str | None] = mapped_column(String(40), nullable=True)
    # Activities only: the time category the activity belongs to.
    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("job_list_items.id", ondelete="RESTRICT"), nullable=True, index=True
    )
    # Categories only: hours in this category count as chargeable.
    is_chargeable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=false())
    # Grades only: staff with this grade see and fill in timesheets for their team.
    can_supervise: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=false())
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=true())
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
