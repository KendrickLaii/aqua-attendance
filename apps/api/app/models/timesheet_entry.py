import uuid
from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, Index, Numeric, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

TIMESHEET_STATUSES = ("draft", "submitted", "approved", "queried")


class TimesheetEntry(Base):
    """One staff member's hours on one day for one Job or non-chargeable activity."""

    __tablename__ = "timesheet_entries"
    __table_args__ = (Index("ix_timesheet_entries_staff_date", "staff_unit_id", "work_date"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    staff_unit_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("units.id", ondelete="RESTRICT"), nullable=False)
    work_date: Mapped[date] = mapped_column(Date, nullable=False)
    category_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("job_list_items.id", ondelete="RESTRICT"), nullable=False)
    job_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("jobs.id", ondelete="RESTRICT"), nullable=True, index=True
    )
    activity_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("job_list_items.id", ondelete="RESTRICT"), nullable=True
    )
    role_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("job_list_items.id", ondelete="RESTRICT"), nullable=True)
    phase_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("job_list_items.id", ondelete="RESTRICT"), nullable=True
    )
    work_location_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("job_list_items.id", ondelete="RESTRICT"), nullable=True
    )
    # Grade at the time the line was saved, so later promotions do not rewrite history.
    audit_grade_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("job_list_items.id", ondelete="RESTRICT"), nullable=True
    )
    normal_hours: Mapped[Decimal] = mapped_column(Numeric(4, 1), nullable=False, default=0)
    ot_hours: Mapped[Decimal] = mapped_column(Numeric(4, 1), nullable=False, default=0)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft", index=True)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Who should approve, fixed when the line is submitted. NULL = admin queue.
    approver_unit_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("units.id", ondelete="SET NULL"), nullable=True, index=True
    )
    reviewed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    review_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    hr_status_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("job_list_items.id", ondelete="RESTRICT"), nullable=True
    )
    # The login that typed the line; differs from the staff when a manager fills it in.
    entered_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    staff = relationship("Unit", foreign_keys=[staff_unit_id], lazy="raise")
    approver = relationship("Unit", foreign_keys=[approver_unit_id], lazy="raise")
    job = relationship("Job", lazy="raise")
    category = relationship("JobListItem", foreign_keys=[category_id], lazy="raise")
    activity = relationship("JobListItem", foreign_keys=[activity_id], lazy="raise")
    role = relationship("JobListItem", foreign_keys=[role_id], lazy="raise")
    phase = relationship("JobListItem", foreign_keys=[phase_id], lazy="raise")
    work_location = relationship("JobListItem", foreign_keys=[work_location_id], lazy="raise")
    audit_grade = relationship("JobListItem", foreign_keys=[audit_grade_id], lazy="raise")
    hr_status = relationship("JobListItem", foreign_keys=[hr_status_id], lazy="raise")
    reviewed_by = relationship("User", foreign_keys=[reviewed_by_user_id], lazy="raise")
    entered_by = relationship("User", foreign_keys=[entered_by_user_id], lazy="raise")
