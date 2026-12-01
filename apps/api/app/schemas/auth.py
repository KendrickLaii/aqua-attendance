from pydantic import BaseModel, Field, field_validator

from app.schemas.user import check_password_bytes


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class TokenRefresh(BaseModel):
    refresh_token: str | None = None


class ChangePassword(BaseModel):
    current_password: str = Field(max_length=128)
    new_password: str = Field(min_length=6, max_length=128)

    @field_validator('new_password')
    @classmethod
    def password_fits_bcrypt(cls, v: str) -> str:
        return check_password_bytes(v)


class QRPayload(BaseModel):
    """Returned to client so they can display it as a QR code.

    The token does not expire on its own; it is invalidated only when the
    unit's `qr_token_version` is bumped via the refresh endpoint.
    `token_version` is included so clients can detect rotation.
    """

    qr_token: str
    token_version: int
