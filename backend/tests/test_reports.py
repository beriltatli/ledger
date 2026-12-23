from datetime import date

import pytest
from sqlalchemy.orm import Session

from app.core.errors import InvalidInputError
from app.core.money import Currency
from app.services.reports import ReportService
from app.services.transactions import TransactionService
from tests.conftest import Book

JANUARY, MARCH = date(2026, 1, 1), date(2026, 3, 31)
TRY = Currency.TRY


@pytest.fixture
def report(session: Session, book: Book) -> ReportService:
    post = TransactionService(session).create
    post(book.user_id, book.transfer("2025-11-01", 5_000, book.bank, book.equity))
    post(book.user_id, book.earn("2026-01-15", 10_000))
    post(book.user_id, book.spend("2026-01-31", 3_000, book.rent))
    post(book.user_id, book.transfer("2026-03-01", 800, book.expense, book.card, book.food))
    post(book.user_id, book.spend("2026-03-02", 50))
    post(book.user_id, book.transfer("2026-03-20", 500, book.card, book.bank))  # card payment
    return ReportService(session)


def test_income_vs_expense_fills_empty_months(report: ReportService, book: Book) -> None:
    result = report.income_vs_expense(book.user_id, JANUARY, MARCH, TRY)
    assert [
        (m.month.month, m.income_minor, m.expense_minor, m.net_minor) for m in result.months
    ] == [
        (1, 10_000, 3_000, 7_000),
        (2, 0, 0, 0),
        (3, 0, 850, -850),
    ]


def test_net_worth_carries_earlier_balances(report: ReportService, book: Book) -> None:
    result = report.net_worth(book.user_id, JANUARY, MARCH, TRY)
    assert [
        (p.date, p.assets_minor, p.liabilities_minor, p.net_worth_minor) for p in result.points
    ] == [
        (date(2026, 1, 31), 12_000, 0, 12_000),
        (date(2026, 2, 28), 12_000, 0, 12_000),
        (date(2026, 3, 31), 11_450, 300, 11_150),
    ]


def test_net_worth_change_equals_net_income(report: ReportService, book: Book) -> None:
    """The accounting identity that ties the reports together."""
    flows = report.income_vs_expense(book.user_id, JANUARY, MARCH, TRY).months
    points = report.net_worth(book.user_id, date(2025, 12, 1), MARCH, TRY).points
    assert points[-1].net_worth_minor - points[0].net_worth_minor == sum(m.net_minor for m in flows)


def test_spending_by_category(report: ReportService, book: Book) -> None:
    result = report.spending_by_category(book.user_id, JANUARY, MARCH, TRY)
    assert [(c.category_name, c.amount_minor) for c in result.categories] == [
        ("Rent", 3_000),
        ("Food", 800),
        ("Uncategorised", 50),
    ]
    assert result.total_minor == 3_850


def test_currency_and_user_isolation(report: ReportService, session: Session, book: Book) -> None:
    other = Book(session, "eve@example.com")
    for user_id, currency in ((book.user_id, Currency.USD), (other.user_id, TRY)):
        assert report.spending_by_category(user_id, JANUARY, MARCH, currency).total_minor == 0
        assert report.net_worth(user_id, JANUARY, MARCH, currency).points[-1].net_worth_minor == 0


def test_period_validation(report: ReportService, book: Book) -> None:
    with pytest.raises(InvalidInputError, match="must not be after"):
        report.net_worth(book.user_id, MARCH, JANUARY, TRY)
    with pytest.raises(InvalidInputError, match="must not be after"):
        report.spending_by_category(book.user_id, MARCH, JANUARY, TRY)
    with pytest.raises(InvalidInputError, match="at most 120 months"):
        report.income_vs_expense(book.user_id, date(2000, 1, 1), MARCH, TRY)


def test_csv_exports(report: ReportService, book: Book) -> None:
    flows = report.income_vs_expense_csv(book.user_id, JANUARY, MARCH, TRY).splitlines()
    assert flows[0] == "month,income,expense,net,currency"
    assert flows[3] == "2026-03,0.00,8.50,-8.50,TRY"
    worth = report.net_worth_csv(book.user_id, JANUARY, MARCH, TRY).splitlines()
    assert worth[3] == "2026-03-31,114.50,3.00,111.50,TRY"
    spending = report.spending_by_category_csv(book.user_id, JANUARY, MARCH, TRY).splitlines()
    assert spending[1] == "Rent,30.00,TRY"
