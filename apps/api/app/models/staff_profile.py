import uuid
from datetime import date, datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, Numeric, String, Text, inspect, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.unit import Unit


class StaffApprover(Base):
    """One of the people who may approve this staff member's timesheets. Any one of them is enough."""

    __tablename__ = "staff_approvers"

    staff_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("staff_profiles.id", ondelete="CASCADE"), primary_key=True)
    approver_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("units.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")


class StaffProfile(Base):
    """Staff-specific profile data linked to a unit."""

    __tablename__ = "staff_profiles"

    id: Mapped[uuid.UUID] = mapped_column(ForeignKey("units.id", ondelete="CASCADE"), primary_key=True)

    # Personal information
    gender: Mapped[str | None] = mapped_column(String(20), nullable=True)
    date_of_birth: Mapped[date | None] = mapped_column(Date, nullable=True)

    # Employment information
    employee_id: Mapped[str | None] = mapped_column(String(100), nullable=True, unique=True)
    employment_type: Mapped[str | None] = mapped_column(String(20), nullable=True)
    department: Mapped[str | None] = mapped_column(String(100), nullable=True)
    position: Mapped[str | None] = mapped_column(String(100), nullable=True)

    # Compensation (basic info, details in separate payroll system)
    salary_grade: Mapped[str | None] = mapped_column(String(50), nullable=True)

    # Pay rates for slot-based payroll (1 slot = 15 min = 0.25h)
    pay_type: Mapped[str | None] = mapped_column(String(20), nullable=True)  # hourly / monthly
    hourly_rate: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)
    monthly_salary: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)
    ot_multiplier: Mapped[float | None] = mapped_column(Numeric(4, 2), nullable=True, default=1.5)
    # Commission % of paid invoices where this staff is the invoice Tutor (NULL = no commission)
    commission_rate: Mapped[float | None] = mapped_column(Numeric(5, 2), nullable=True)

    # Work information
    work_schedule: Mapped[str | None] = mapped_column(String(255), nullable=True)
    supervisor_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("units.id"), nullable=True)

    # Job Management (CPA): audit grade from Lists, and who approves this staff's
    # non-chargeable time and own-level chargeable time.
    audit_grade_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("job_list_items.id", ondelete="SET NULL"), nullable=True
    )
    default_approver_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("units.id", ondelete="SET NULL"), nullable=True
    )
    # Whether HR expects a weekly timesheet from this person.
    requires_timesheet: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=true())

    # Notes
    employment_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Whether this staff may log into the mobile app and scan others' QR codes.
    can_take_attendance: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=true()
    )

    # Hashed 6-digit PIN for the staff shift portal. Plaintext is shown once at reset.
    shift_pin_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    shift_pin_set_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    approver_links: Mapped[list[StaffApprover]] = relationship(
        StaffApprover,
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="selectin",
        order_by=StaffApprover.sort_order,
    )

    @property
    def approver_ids(self) -> list[uuid.UUID]:
        """Every approver, first one first. default_approver_id mirrors the first."""
        ids = [self.default_approver_id] if self.default_approver_id else []
        if "approver_links" not in inspect(self).unloaded:
            ids += [link.approver_id for link in self.approver_links if link.approver_id not in ids]
        return ids

    def set_approvers(self, ids: list[uuid.UUID]) -> None:
        ids = list(dict.fromkeys(ids))
        current = {link.approver_id: link for link in self.approver_links}
        links = []
        for order, approver_id in enumerate(ids):
            link = current.get(approver_id) or StaffApprover(approver_id=approver_id)
            link.sort_order = order
            links.append(link)
        self.approver_links = links
        self.default_approver_id = ids[0] if ids else None

    @property
    def shift_pin_set(self) -> bool:
        return bool(self.shift_pin_hash)

    # Relationships
    unit: Mapped["Unit"] = relationship(
        "Unit", back_populates="staff_profile", foreign_keys=[id]
    )
    supervisor: Mapped["Unit"] = relationship("Unit", foreign_keys=[supervisor_id])
