from pydantic import BaseModel, Field

from app.core.money import Currency
from app.schemas.common import InputModel, Month, PositiveMinor


class BudgetCreate(InputModel):
    category_id: int
    month: Month
    currency: Currency = Currency.TRY
    limit_minor: PositiveMinor


class BudgetUpdate(InputModel):
    limit_minor: PositiveMinor


class BudgetCopy(InputModel):
    from_month: Month
    to_month: Month


class BudgetFilters(BaseModel):
    month: Month | None = None
    category_id: int | None = None
    currency: Currency | None = None


class BudgetRead(BaseModel):
    id: int
    category_id: int
    category_name: str
    month: Month
    currency: Currency
    limit_minor: int
    spent_minor: int = Field(description="Net spending in the month; refunds reduce it")
    remaining_minor: int = Field(description="Negative when over budget")
    is_over_budget: bool = Field(description="True when spent is strictly above the limit")
