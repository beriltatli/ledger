"""Exact money arithmetic on integer minor units (kuruş, cents). Floats are never accepted."""

import re
from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum
from typing import Literal, Self

from app.core.errors import MoneyError


class Currency(StrEnum):
    """Supported currencies. All of them have exactly two decimal places."""

    TRY = "TRY"
    USD = "USD"
    EUR = "EUR"
    GBP = "GBP"


NumberFormat = Literal["tr", "en"]

SYMBOLS = {Currency.TRY: "₺", Currency.USD: "$", Currency.EUR: "€", Currency.GBP: "£"}
MINOR_PER_MAJOR = 100
# Keeps sums far away from the limits of BIGINT and of JavaScript's safe integers.
MAX_AMOUNT_MINOR = 10**13

_CURRENCY_MARKS = re.compile(r"₺|\$|€|£|\b(?:TRY|TL|USD|EUR|GBP)\b", re.IGNORECASE)
_NUMBER = {
    # Grouped ("1.234,56") or ungrouped ("1234,56"); anything in between is a typo, not a number.
    "tr": re.compile(r"(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d{1,2}))?"),
    "en": re.compile(r"(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d{1,2}))?"),
}


def parse_minor(text: str, number_format: NumberFormat = "tr") -> int:
    """Parse a human-written amount into minor units.

    Accepts a leading or trailing sign, accounting parentheses, and currency marks:
    ``1.234,56``, ``-1.234,56 TL``, ``(250,00)``, ``₺12,5``, ``99,90-``.
    """
    cleaned = _CURRENCY_MARKS.sub("", text.replace("\u2212", "-"))
    cleaned = re.sub(r"\s", "", cleaned)
    negative = False
    if cleaned.startswith("(") and cleaned.endswith(")"):
        negative, cleaned = True, cleaned[1:-1]
    elif cleaned[:1] in ("+", "-"):
        negative, cleaned = cleaned[0] == "-", cleaned[1:]
    elif cleaned[-1:] in ("+", "-"):
        negative, cleaned = cleaned[-1] == "-", cleaned[:-1]

    match = _NUMBER[number_format].fullmatch(cleaned)
    if match is None or not cleaned.isascii():
        example = "1.234,56" if number_format == "tr" else "1,234.56"
        raise MoneyError(f"'{text.strip()}' is not a valid amount (expected e.g. {example})")
    whole = int(re.sub(r"[.,]", "", match[1]))
    fraction = int((match[2] or "").ljust(2, "0"))
    minor = whole * MINOR_PER_MAJOR + fraction
    if minor > MAX_AMOUNT_MINOR:
        raise MoneyError(f"'{text.strip()}' is too large")
    return -minor if negative else minor


@dataclass(frozen=True, slots=True, order=False)
class Money:
    """An amount in minor units together with its currency."""

    minor: int
    currency: Currency = Currency.TRY

    def __post_init__(self) -> None:
        # bool is an int subclass, so it needs its own check.
        if not isinstance(self.minor, int) or isinstance(self.minor, bool):
            raise MoneyError("Money must be created from integer minor units")

    @classmethod
    def parse(
        cls,
        text: str,
        currency: Currency = Currency.TRY,
        number_format: NumberFormat = "tr",
    ) -> Self:
        return cls(parse_minor(text, number_format), currency)

    @classmethod
    def total(cls, items: Iterable["Money"], currency: Currency = Currency.TRY) -> "Money":
        result = Money(0, currency)
        for item in items:
            result += item
        return result

    def _minor_of(self, other: "Money") -> int:
        if other.currency != self.currency:
            raise MoneyError(f"Cannot combine {self.currency} with {other.currency}")
        return other.minor

    def __add__(self, other: "Money") -> "Money":
        return Money(self.minor + self._minor_of(other), self.currency)

    def __sub__(self, other: "Money") -> "Money":
        return Money(self.minor - self._minor_of(other), self.currency)

    def __neg__(self) -> "Money":
        return Money(-self.minor, self.currency)

    def __lt__(self, other: "Money") -> bool:
        return self.minor < self._minor_of(other)

    def __le__(self, other: "Money") -> bool:
        return self.minor <= self._minor_of(other)

    def to_plain(self) -> str:
        """Machine-readable decimal string, e.g. ``-1234.56``."""
        whole, fraction = divmod(abs(self.minor), MINOR_PER_MAJOR)
        return f"{'-' if self.minor < 0 else ''}{whole}.{fraction:02d}"

    def __str__(self) -> str:
        """Turkish display format, e.g. ``-₺1.234,56``."""
        whole, fraction = divmod(abs(self.minor), MINOR_PER_MAJOR)
        grouped = f"{whole:,}".replace(",", ".")
        sign = "-" if self.minor < 0 else ""
        return f"{sign}{SYMBOLS[self.currency]}{grouped},{fraction:02d}"
