import datetime as dt
from enum import StrEnum
from typing import Literal, Self

from pydantic import BaseModel, Field, model_validator

from app.core.money import NumberFormat
from app.schemas.common import InputModel

DateFormat = Literal["dd.MM.yyyy", "dd/MM/yyyy", "yyyy-MM-dd", "MM/dd/yyyy"]
Delimiter = Literal[";", ",", "\t", "|"]


class ColumnMapping(InputModel):
    """Zero-based column positions. Use either one signed column or an in/out pair."""

    date: int = Field(ge=0)
    description: int = Field(ge=0)
    amount: int | None = Field(None, ge=0)
    money_in: int | None = Field(None, ge=0, description="'Alacak' on Turkish statements")
    money_out: int | None = Field(None, ge=0, description="'Borç' on Turkish statements")

    @model_validator(mode="after")
    def _one_amount_style(self) -> Self:
        pair = self.money_in is not None and self.money_out is not None
        partial = self.money_in is not None or self.money_out is not None
        if (self.amount is not None) == partial or partial != pair:
            raise ValueError("Map either 'amount', or both 'money_in' and 'money_out'")
        return self


class ImportOptions(InputModel):
    account_id: int = Field(description="The bank or card account the statement belongs to")
    income_account_id: int = Field(description="Counter account for money in")
    expense_account_id: int = Field(description="Counter account for money out")
    columns: ColumnMapping
    delimiter: Delimiter = ";"
    header_row: int = Field(0, ge=0, description="Zero-based row holding the column names")
    date_format: DateFormat = "dd.MM.yyyy"
    number_format: NumberFormat = "tr"
    invert_amounts: bool = Field(
        False, description="For card statements listing purchases as positive"
    )
    row_categories: dict[int, int] = Field(
        default_factory=dict, description="Row number to category id"
    )
    excluded_rows: set[int] = Field(default_factory=set)
    include_duplicates: bool = False


class CsvInspection(BaseModel):
    delimiter: Delimiter
    header_row: int
    columns: list[str]
    sample_rows: list[list[str]]
    suggested_columns: dict[str, int]


class RowStatus(StrEnum):
    READY = "ready"
    DUPLICATE = "duplicate"
    EXCLUDED = "excluded"
    ERROR = "error"


class ImportRow(BaseModel):
    row: int
    status: RowStatus
    date: dt.date | None = None
    description: str = ""
    amount_minor: int | None = Field(None, description="Positive for money in")
    category_id: int | None = None
    message: str | None = None


class ImportPreview(BaseModel):
    rows: list[ImportRow]
    counts: dict[RowStatus, int]


class ImportResult(BaseModel):
    imported: int
    skipped_duplicates: int
    skipped_errors: int
    transaction_ids: list[int]
