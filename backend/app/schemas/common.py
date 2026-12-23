from datetime import date
from typing import Annotated, Generic, TypeVar

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StrictInt,
    StringConstraints,
    computed_field,
)

from app.core.dates import month_start
from app.core.money import MAX_AMOUNT_MINOR

T = TypeVar("T")

# Strict: 12.5 or "12" is rejected instead of being silently coerced.
PositiveMinor = Annotated[StrictInt, Field(gt=0, le=MAX_AMOUNT_MINOR, examples=[123456])]
NonNegativeMinor = Annotated[StrictInt, Field(ge=0, le=MAX_AMOUNT_MINOR, examples=[123456])]
Month = Annotated[
    date,
    AfterValidator(month_start),
    Field(
        description="Any day of the month; it is normalised to the first", examples=["2026-01-01"]
    ),
]


def text(max_length: int) -> StringConstraints:
    return StringConstraints(strip_whitespace=True, min_length=1, max_length=max_length)


class InputModel(BaseModel):
    """Request bodies reject unknown fields, so typos fail loudly."""

    model_config = ConfigDict(extra="forbid")


class OrmModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class PageParams(BaseModel):
    page: int = Field(1, ge=1, le=1_000_000)
    page_size: int = Field(50, ge=1, le=200)

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int

    @computed_field  # type: ignore[prop-decorator]
    @property
    def pages(self) -> int:
        return -(-self.total // self.page_size)


class ErrorResponse(BaseModel):
    code: str
    detail: str
