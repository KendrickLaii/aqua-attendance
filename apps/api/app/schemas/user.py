import uuid
from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from app.models.user import Role


def _flex_email(value: object) -> str:
    """
    Allows internal domains (e.g. *.local used in seeds) — stricter EmailStr rejects those.
    """
    if not isinstance(value, str):
        raise ValueError('email must be a string')

    normalized = value.strip()
    if not (3 <= len(normalized) <= 255):
        raise ValueError('email must be 3–255 characters')

    if normalized.count('@') != 1:
        raise ValueError('email must contain exactly one @')

    local_part, _, domain_part = normalized.partition('@')
    if not local_part or not domain_part:
        raise ValueError('email must have non-empty parts before and after @')

    if any(c.isspace() for c in local_part) or any(c.isspace() for c in domain_part):
        raise ValueError('email must not contain whitespace in the local or domain part')

    return normalized.lower()


BCRYPT_MAX_BYTES = 72


def check_password_bytes(value: str | None) -> str | None:
    """bcrypt ignores everything after 72 bytes, so reject longer new passwords."""
    if value is not None and len(value.encode("utf-8")) > BCRYPT_MAX_BYTES:
        raise ValueError(f"password must be at most {BCRYPT_MAX_BYTES} bytes")
    return value


class UserCreate(BaseModel):
    username: str = Field(min_length=1, max_length=100)

    @field_validator('username', mode='before')
    @classmethod
    def strip_username(cls, v: object) -> str:
        if not isinstance(v, str):
            raise ValueError('username must be a string')
        stripped = v.strip()
        return stripped

    email: str = Field(min_length=3, max_length=255)

    @field_validator('email', mode='before')
    @classmethod
    def normalize_create_email(cls, v: object) -> str:
        return _flex_email(v)

    password: str = Field(min_length=6, max_length=128)
    full_name: str = Field(default="", max_length=255)
    role: Role = Role.admin
    location_ids: list[uuid.UUID] = Field(default_factory=list)
    staff_unit_id: uuid.UUID | None = None
    is_hr_reviewer: bool = False
    hr_can_review_own: bool = False

    @field_validator('password')
    @classmethod
    def password_fits_bcrypt(cls, v: str) -> str:
        return check_password_bytes(v)


class UserUpdate(BaseModel):
    email: str | None = Field(default=None, min_length=3, max_length=255)

    @field_validator('email', mode='before')
    @classmethod
    def normalize_update_email(cls, v: object) -> str | None:
        if v is None:
            return None
        if isinstance(v, str) and not v.strip():
            return None
        return _flex_email(v)

    password: str | None = Field(default=None, min_length=6, max_length=128)
    full_name: str | None = None
    role: Role | None = None
    is_active: bool | None = None
    location_ids: list[uuid.UUID] | None = None
    staff_unit_id: uuid.UUID | None = None
    is_hr_reviewer: bool | None = None
    hr_can_review_own: bool | None = None

    @field_validator('password')
    @classmethod
    def password_fits_bcrypt(cls, v: str | None) -> str | None:
        return check_password_bytes(v)


class UserOut(BaseModel):
    id: uuid.UUID
    username: str
    email: str
    full_name: str
    role: str
    is_active: bool
    location_ids: list[uuid.UUID] = Field(default_factory=list)
    sees_all_teams: bool = False
    staff_unit_id: uuid.UUID | None = None
    is_hr_reviewer: bool = False
    hr_can_review_own: bool = False
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class UserLogin(BaseModel):
    username: str = Field(max_length=100)
    password: str = Field(max_length=128)

    @field_validator('username', mode='before')
    @classmethod
    def strip_login_username(cls, v: object) -> str:
        if not isinstance(v, str):
            raise ValueError('username must be a string')
        return v.strip()
