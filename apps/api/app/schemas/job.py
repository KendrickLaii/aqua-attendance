import uuid
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, computed_field

EntityCategory = Literal["pie", "non_pie"]
JobStatus = Literal["active", "closed"]

ARCHIVE_DAYS = 60


class JobCreate(BaseModel):
    location_id: uuid.UUID
    client_id: uuid.UUID
    code: str = Field(min_length=1, max_length=50)
    engagement: str = Field(min_length=1, max_length=255)
    entity_category: EntityCategory = "non_pie"
    stock_code: str | None = Field(default=None, max_length=50)
    year_end: str | None = Field(default=None, max_length=20)
    partner_id: uuid.UUID | None = None
    eqr_id: uuid.UUID | None = None
    manager_id: uuid.UUID | None = None
    budget_hours: Decimal | None = Field(default=None, ge=0, max_digits=8, decimal_places=2)
    report_date: date | None = None
    status: JobStatus = "active"
    notes: str | None = None


class JobUpdate(BaseModel):
    location_id: uuid.UUID | None = None
    client_id: uuid.UUID | None = None
    code: str | None = Field(default=None, min_length=1, max_length=50)
    engagement: str | None = Field(default=None, min_length=1, max_length=255)
    entity_category: EntityCategory | None = None
    stock_code: str | None = Field(default=None, max_length=50)
    year_end: str | None = Field(default=None, max_length=20)
    partner_id: uuid.UUID | None = None
    eqr_id: uuid.UUID | None = None
    manager_id: uuid.UUID | None = None
    budget_hours: Decimal | None = Field(default=None, ge=0, max_digits=8, decimal_places=2)
    report_date: date | None = None
    status: JobStatus | None = None
    notes: str | None = None


class JobPersonRef(BaseModel):
    id: uuid.UUID
    code: str
    full_name: str

    model_config = {"from_attributes": True}


class JobTeamRef(BaseModel):
    id: uuid.UUID
    name_en: str | None = None
    name_zh: str | None = None

    model_config = {"from_attributes": True}


class JobOut(BaseModel):
    id: uuid.UUID
    location_id: uuid.UUID
    client_id: uuid.UUID
    code: str
    engagement: str
    entity_category: EntityCategory
    stock_code: str | None = None
    year_end: str | None = None
    partner_id: uuid.UUID | None = None
    eqr_id: uuid.UUID | None = None
    manager_id: uuid.UUID | None = None
    budget_hours: float | None = None
    report_date: date | None = None
    status: JobStatus
    notes: str | None = None
    location: JobTeamRef | None = None
    client: JobPersonRef | None = None
    partner: JobPersonRef | None = None
    eqr: JobPersonRef | None = None
    manager: JobPersonRef | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}

    @computed_field
    @property
    def archive_deadline(self) -> date | None:
        """HKSA 230: the audit file must be assembled within 60 days of the report date."""
        return self.report_date + timedelta(days=ARCHIVE_DAYS) if self.report_date else None
