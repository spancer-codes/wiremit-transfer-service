from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator
from pydantic.alias_generators import to_camel

from .fees import CENT

MIN_AMOUNT = Decimal("10")
MAX_AMOUNT = Decimal("1000")


class CamelModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, from_attributes=True)


class TransferCreate(CamelModel):
    customer_id: int = Field(gt=0)
    recipient_id: int = Field(gt=0)
    amount: Decimal

    @field_validator("amount")
    @classmethod
    def check_amount(cls, v: Decimal) -> Decimal:
        if not v.is_finite():
            raise ValueError("amount must be a finite number")
        if v != v.quantize(CENT):
            raise ValueError("amount can have at most 2 decimal places")
        if not (MIN_AMOUNT <= v <= MAX_AMOUNT):
            raise ValueError("amount must be between 10 and 1000")
        return v.quantize(CENT)


class TransferOut(CamelModel):
    id: int
    customer_id: int
    recipient_id: int
    amount: Decimal
    fee: Decimal
    total: Decimal
    status: str
    created_at: datetime
