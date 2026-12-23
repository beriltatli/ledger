"""Calendar helpers. A month is always represented by its first day."""

import calendar
from collections.abc import Iterator
from datetime import date, timedelta


def month_start(day: date) -> date:
    return day.replace(day=1)


def add_months(day: date, months: int) -> date:
    """Shift by whole months, clamping to the last day (31 Jan + 1 month = 28/29 Feb)."""
    index = day.year * 12 + day.month - 1 + months
    year, month = divmod(index, 12)
    return date(year, month + 1, min(day.day, calendar.monthrange(year, month + 1)[1]))


def month_end(day: date) -> date:
    return add_months(month_start(day), 1) - timedelta(days=1)


def iter_months(first: date, last: date) -> Iterator[date]:
    current = month_start(first)
    while current <= last:
        yield current
        current = add_months(current, 1)
