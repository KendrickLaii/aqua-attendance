import uuid
from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import JSON, Boolean, Date, DateTime, ForeignKey, Index, Integer, Numeric, String, Text, Uuid, false
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

TIMESHEET_STATUSES = ("draft", "submitted", "approved", "queried")


class TimesheetEntryApprover(Base):
    """Who may approve a submitted line, fixed at submission. Any one of them is enough."""

    __tablename__ = "timesheet_entry_approvers"

    entry_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("timesheet_entries.id", ondelete="CASCADE"), primary_key=True
    )
    approver_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("units.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")

    approver = relationship("Unit", lazy="raise")


class TimesheetEvent(Base):
    """Append-only history of a timesheet line.

    entry_id has no foreign key so the history outlives a deleted line, and the
    names are copied so it outlives a deleted login.
    """

    __tablename__ = "timesheet_events"
    __table_args__ = (Index("ix_timesheet_events_staff_date", "staff_unit_id", "work_date"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    entry_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False, index=True)
    staff_unit_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("units.id", ondelete="CASCADE"), nullable=False)
    work_date: Mapped[date] = mapped_column(Date, nullable=False)
    action: Mapped[str] = mapped_column(String(30), nullable=False)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    actor_name: Mapped[str] = mapped_column(String(255), nullable=False)
    # True when someone other than the staff member changed or submitted the line.
    on_behalf: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=false())
    # True when an HR reviewer reviewed their own line.
    self_review: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=false())
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    summary: Mapped[str | None] = mapped_column(String(255), nullable=True)
    changes: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )


class JobSetting(Base):
    """Per-site Job Management settings, such as the firm name in the declaration."""

    __tablename__ = "job_settings"

    key: Mapped[str] = mapped_column(String(50), primary_key=True)
    value: Mapped[str] = mapped_column(String(255), nullable=False, default="")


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
    # Lateness is judged on the first submission, so a correction does not make a line late.
    first_submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Who should approve, fixed when the line is submitted. NULL = admin queue.
    approver_unit_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("units.id", ondelete="SET NULL"), nullable=True, index=True
    )
    reviewed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reviewed_by_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    review_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    hr_status_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("job_list_items.id", ondelete="RESTRICT"), nullable=True
    )
    hr_reviewed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    hr_reviewed_by_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    hr_reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    hr_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    # The login that typed the line; differs from the staff when a manager fills it in.
    entered_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    # Names of the people who filled in, edited or submitted the line for the staff member.
    entered_by_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    edited_by_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    submitted_by_name: Mapped[str | None] = mapped_column(String(255), nullable=True)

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
    approver_links: Mapped[list[TimesheetEntryApprover]] = relationship(
        TimesheetEntryApprover,
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="raise",
        order_by=TimesheetEntryApprover.sort_order,
    )

    @property
    def approver_ids(self) -> list[uuid.UUID]:
        ids = [self.approver_unit_id] if self.approver_unit_id else []
        return ids + [link.approver_id for link in self.approver_links if link.approver_id not in ids]

    def set_approvers(self, ids: list[uuid.UUID]) -> None:
        current = {link.approver_id: link for link in self.approver_links}
        links = []
        for order, approver_id in enumerate(ids):
            link = current.get(approver_id) or TimesheetEntryApprover(approver_id=approver_id)
            link.sort_order = order
            links.append(link)
        self.approver_links = links
        self.approver_unit_id = ids[0] if ids else None
