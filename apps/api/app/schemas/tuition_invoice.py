import uuid
import datetime as dt
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, model_validator


TuitionInvoiceStatusLiteral = Literal["draft", "issued", "paid", "void"]

# Billing month of a manual invoice, e.g. "2026-10".
PERIOD_PATTERN = r"^\d{4}-(0[1-9]|1[0-2])$"

InvoiceCurrencyLiteral = Literal["HKD", "USD", "CNY", "EUR", "GBP", "SGD", "JPY"]


class TuitionInvoiceLineOut(BaseModel):
    id: uuid.UUID
    invoice_id: uuid.UUID
    enrollment_id: uuid.UUID | None = None
    sku_id: uuid.UUID | None = None
    sku_code: str
    name_zh: str
    billing_unit: str
    unit_price: float
    quantity: float
    amount: float
    month_label: str | None = None
    staff_name: str | None = None
    purchase_id: uuid.UUID | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class LinkedCreditNoteOut(BaseModel):
    id: uuid.UUID
    invoice_no: str | None = None


class TuitionInvoiceOut(BaseModel):
    id: uuid.UUID
    unit_id: uuid.UUID | None = None
    unit_name: str | None = None
    unit_code: str | None = None
    manual_student_name: str | None = None
    staff_name: str | None = None
    tutor_unit_id: uuid.UUID | None = None
    payable_to_name: str | None = None
    payee_name: str | None = None
    location_id: uuid.UUID
    period_start: date
    period_end: date
    issue_date: date | None = None
    annual_return_deadline: date | None = None
    status: TuitionInvoiceStatusLiteral
    kind: str
    total: float
    currency: str = "HKD"
    top_notes: str | None = None
    notes: str | None = None
    invoice_no: str | None = None
    receipt_no: str | None = None
    source_invoice_id: uuid.UUID | None = None
    source_invoice_no: str | None = None
    linked_credit_notes: list[LinkedCreditNoteOut] = Field(default_factory=list)
    issued_at: datetime | None = None
    lines: list[TuitionInvoiceLineOut] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class TuitionInvoiceUpdate(BaseModel):
    status: TuitionInvoiceStatusLiteral | None = None
    currency: InvoiceCurrencyLiteral | None = None
    top_notes: str | None = None
    notes: str | None = None
    invoice_no: str | None = Field(default=None, max_length=50)
    staff_name: str | None = Field(default=None, max_length=255)
    tutor_unit_id: uuid.UUID | None = None
    payable_to_name: str | None = Field(default=None, max_length=255)
    payee_name: str | None = Field(default=None, max_length=255)
    period: str | None = Field(default=None, pattern=PERIOD_PATTERN)
    # Printed date. Credit notes also move their billing day to this date.
    # `dt.date` because the field name shadows the imported `date` type.
    date: dt.date | None = None
    annual_return_deadline: dt.date | None = None
    lines: list["TuitionInvoiceManualLine"] | None = None


class LeftoverPurchaseOut(BaseModel):
    unit_code: str | None = None
    unit_name: str | None = None
    sku_code: str | None = None
    purchased_at: date
    purchased_quantity: int


class GenerateSupplementLineOut(BaseModel):
    sku_code: str | None = None
    name_zh: str
    billing_unit: str
    quantity: Decimal
    unit_price: Decimal
    amount: Decimal


class GenerateSupplementOut(BaseModel):
    unit_id: uuid.UUID
    unit_code: str | None = None
    unit_name: str | None = None
    prior_invoice_nos: list[str] = Field(default_factory=list)
    lines: list[GenerateSupplementLineOut] = Field(default_factory=list)
    total: Decimal
    is_new: bool = False


class GenerateCreditNeededOut(BaseModel):
    unit_id: uuid.UUID
    unit_code: str | None = None
    unit_name: str | None = None
    invoice_no: str | None = None
    invoice_status: str
    sku_code: str | None = None
    name_zh: str
    amount: Decimal
    reason: str


class TuitionInvoiceGenerateResult(BaseModel):
    created: int
    updated: int
    skipped: int
    deleted: int = 0
    leftover_unbilled: int = 0
    leftover_purchases: list[LeftoverPurchaseOut] = Field(default_factory=list)
    supplements: list[GenerateSupplementOut] = Field(default_factory=list)
    needs_credit_note: list[GenerateCreditNeededOut] = Field(default_factory=list)


class TuitionInvoiceNextNo(BaseModel):
    next_no: int
    invoice_no: str | None = None


class TuitionInvoiceManualLine(BaseModel):
    id: uuid.UUID | None = None
    month: str = Field(..., max_length=50)
    course: str = Field(..., max_length=255)
    fee: float
    qty: float
    staff_name: str | None = Field(default=None, max_length=255)
    # Set when this line settles an unbilled per-session EnrollmentPurchase:
    # the typed `fee` is the charged price (purchases may have no price yet);
    # quantity always comes from the purchase so a package is billed whole.
    purchase_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def purchase_fee_not_negative(self):
        if self.purchase_id is not None and self.fee < 0:
            raise ValueError("Session package lines cannot have a negative fee")
        if self.purchase_id is not None and self.qty < 0:
            raise ValueError("Session package lines cannot have a negative quantity")
        if self.qty < 0 and self.fee < 0:
            raise ValueError("A credit line cannot have both a negative price and a negative quantity")
        return self


class TuitionInvoiceManualCreate(BaseModel):
    date: date
    # Billing month ("YYYY-MM"). Omitted → latest line month, else the date's
    # month. Ignored for credit notes, which stay on their date.
    period: str | None = Field(default=None, pattern=PERIOD_PATTERN)
    location_id: uuid.UUID
    unit_id: uuid.UUID | None = None
    manual_student_name: str | None = Field(default=None, max_length=255)
    # 開單人 — staff/teacher who opened the invoice (commission record).
    staff_name: str | None = Field(default=None, max_length=255)
    # Staff unit the Tutor name resolves to; server overwrites staff_name
    # with the unit's full_name when set.
    tutor_unit_id: uuid.UUID | None = None
    payable_to_name: str | None = Field(default=None, max_length=255)
    payee_name: str | None = Field(default=None, max_length=255)
    invoice_no: str | None = Field(default=None, max_length=50)
    currency: InvoiceCurrencyLiteral = "HKD"
    top_notes: str | None = None
    notes: str | None = None
    annual_return_deadline: dt.date | None = None
    source_invoice_id: uuid.UUID | None = None
    lines: list[TuitionInvoiceManualLine] = Field(default_factory=list)

    @model_validator(mode="after")
    def student_or_name(self):
        if self.unit_id is None and not (self.manual_student_name and self.manual_student_name.strip()):
            raise ValueError("Either unit_id or manual_student_name is required")
        if not self.lines:
            raise ValueError("At least one line is required")
        return self
