import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

JobListKey = Literal["grade", "role", "category", "phase", "location", "hr_status", "activity"]


class JobListItemCreate(BaseModel):
    list_key: JobListKey
    label: str = Field(min_length=1, max_length=120)
    code: str | None = Field(default=None, max_length=30)
    parent_id: uuid.UUID | None = None
    is_chargeable: bool = False
    can_supervise: bool = False
    sort_order: int = Field(default=0, ge=0)
    is_active: bool = True


class JobListItemUpdate(BaseModel):
    label: str | None = Field(default=None, min_length=1, max_length=120)
    code: str | None = Field(default=None, max_length=30)
    parent_id: uuid.UUID | None = None
    is_chargeable: bool | None = None
    can_supervise: bool | None = None
    sort_order: int | None = Field(default=None, ge=0)
    is_active: bool | None = None


class JobListItemOut(BaseModel):
    id: uuid.UUID
    list_key: JobListKey
    label: str
    code: str | None = None
    system_key: str | None = None
    parent_id: uuid.UUID | None = None
    is_chargeable: bool
    can_supervise: bool = False
    sort_order: int
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
