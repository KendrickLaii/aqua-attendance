import uuid
from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, Field

EntityCategory = Literal["pie", "non_pie"]


class GuardianInfo(BaseModel):
    name: str | None = None
    relationship: str | None = None
    phone: str | None = None

    model_config = {"from_attributes": True}


class GuardiansData(BaseModel):
    guardian1: GuardianInfo | None = None
    guardian2: GuardianInfo | None = None

    model_config = {"from_attributes": True}


class StudentProfileCreate(BaseModel):
    gender: str | None = Field(default=None, max_length=20)
    date_of_birth: date | None = None
    school_name: str | None = Field(default=None, max_length=255)
    grade_class: str | None = Field(default=None, max_length=100)
    entity_category: EntityCategory | None = None
    stock_code: str | None = Field(default=None, max_length=50)
    student_id: str | None = Field(default=None, max_length=100)
    guardians: dict[str, Any] | None = None
    academic_notes: str | None = None


class StudentProfileUpdate(BaseModel):
    gender: str | None = Field(default=None, max_length=20)
    date_of_birth: date | None = None
    school_name: str | None = Field(default=None, max_length=255)
    grade_class: str | None = Field(default=None, max_length=100)
    entity_category: EntityCategory | None = None
    stock_code: str | None = Field(default=None, max_length=50)
    student_id: str | None = Field(default=None, max_length=100)
    guardians: dict[str, Any] | None = None
    academic_notes: str | None = None


class StudentProfileOut(BaseModel):
    id: uuid.UUID
    gender: str | None = None
    date_of_birth: date | None = None
    school_name: str | None = None
    grade_class: str | None = None
    entity_category: EntityCategory | None = None
    stock_code: str | None = None
    student_id: str | None = None
    guardians: dict[str, Any] | None = None
    academic_notes: str | None = None

    model_config = {"from_attributes": True}
