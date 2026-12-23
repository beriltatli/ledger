from datetime import date
from typing import Annotated, Self

from pydantic import BaseModel, Field, model_validator

from app.models import Frequency
from app.schemas.common import InputModel, OrmModel, PositiveMinor, text


class RecurringRuleCreate(InputModel):
    description: Annotated[str, text(255)]
    frequency: Frequency
    amount_minor: PositiveMinor
    debit_account_id: int = Field(description="Where the money goes, e.g. an expense account")
    credit_account_id: int = Field(description="Where the money comes from, e.g. a bank account")
    category_id: int | None = None
    start_date: date
    end_date: date | None = None

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if self.end_date and self.end_date < self.start_date:
            raise ValueError("end_date must not be before start_date")
        if self.debit_account_id == self.credit_account_id:
            raise ValueError("The two accounts must be different")
        return self


class RecurringRuleUpdate(InputModel):
    """The schedule (frequency and start date) is fixed; create a new rule to change it."""

    description: Annotated[str, text(255)] | None = None
    amount_minor: PositiveMinor | None = None
    end_date: date | None = None
    is_active: bool | None = None


class RecurringRuleRead(OrmModel):
    id: int
    description: str
    frequency: Frequency
    amount_minor: int
    debit_account_id: int
    credit_account_id: int
    category_id: int | None
    start_date: date
    end_date: date | None
    is_active: bool
    next_date: date | None = Field(description="Next occurrence to be generated, if any")


class SkippedRule(BaseModel):
    rule_id: int
    reason: str


class RecurringRunResult(BaseModel):
    as_of: date
    created_transaction_ids: list[int]
    skipped: list[SkippedRule]
