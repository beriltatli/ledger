import datetime as dt
from typing import Annotated, Self

from pydantic import BaseModel, Field, model_validator

from app.core.money import Currency
from app.schemas.common import InputModel, NonNegativeMinor, OrmModel, text


class EntryCreate(InputModel):
    account_id: int
    category_id: int | None = None
    debit_minor: NonNegativeMinor = 0
    credit_minor: NonNegativeMinor = 0

    @model_validator(mode="after")
    def _exactly_one_side(self) -> Self:
        if (self.debit_minor > 0) == (self.credit_minor > 0):
            raise ValueError("Each entry needs a positive amount on exactly one side")
        return self


class TransactionCreate(InputModel):
    date: dt.date
    description: Annotated[str, text(255)]
    entries: Annotated[list[EntryCreate], Field(max_length=100)]


class EntryRead(OrmModel):
    id: int
    account_id: int
    account_name: str
    category_id: int | None
    category_name: str | None
    debit_minor: int
    credit_minor: int


class TransactionRead(OrmModel):
    id: int
    date: dt.date
    description: str
    currency: Currency
    amount_minor: int = Field(description="Total debits, which equals total credits")
    recurring_rule_id: int | None
    entries: list[EntryRead]


class TransactionFilters(BaseModel):
    date_from: dt.date | None = None
    date_to: dt.date | None = None
    account_id: int | None = None
    category_id: int | None = None
    search: str | None = Field(None, max_length=100, description="Matches the description")
