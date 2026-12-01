import uuid
from typing import Literal

from pydantic import BaseModel, Field


class ClientImportIssue(BaseModel):
    excel_row: int
    code: str | None = None
    name: str | None = None
    level: Literal["warning", "error"]
    message: str
    will_import: bool


class ClientImportResult(BaseModel):
    registered_location_id: uuid.UUID
    scan_location_ids: list[uuid.UUID]
    created: int
    updated: int
    skipped: int
    warnings: int
    errors: int
    issues: list[ClientImportIssue] = Field(default_factory=list)
    committed: bool
