from datetime import date
from typing import Annotated, Self

from pydantic import Field, StrictInt, model_validator

from app.core.money import MAX_AMOUNT_MINOR, Currency
from app.models import AccountType
from app.schemas.common import InputModel, OrmModel, text


class AccountCreate(InputModel):
    name: Annotated[str, text(100)]
    type: AccountType
    currency: Currency = Currency.TRY
    opening_balance_minor: StrictInt = Field(
        0,
        ge=-MAX_AMOUNT_MINOR,
        le=MAX_AMOUNT_MINOR,
        description="Posted against an 'Opening Balances' equity account. "
        "For a liability, a positive value is the amount owed.",
    )
    opening_date: date | None = Field(None, description="Defaults to today")

    @model_validator(mode="after")
    def _opening_balance_needs_balance_sheet_account(self) -> Self:
        if self.opening_balance_minor and self.type not in (
            AccountType.ASSET,
            AccountType.LIABILITY,
        ):
            raise ValueError("Only asset and liability accounts can have an opening balance")
        return self


class AccountUpdate(InputModel):
    name: Annotated[str, text(100)] | None = None
    type: AccountType | None = None
    currency: Currency | None = None
    is_archived: bool | None = None


class AccountRead(OrmModel):
    id: int
    name: str
    type: AccountType
    currency: Currency
    is_archived: bool
    balance_minor: int = Field(
        description="Computed from entries, in the account's natural direction: "
        "debit minus credit for assets and expenses, credit minus debit otherwise"
    )
