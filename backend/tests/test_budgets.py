from datetime import date

import pytest
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, InvalidInputError
from app.core.money import Currency
from app.models import Account, AccountType
from app.schemas.budget import BudgetCopy, BudgetCreate, BudgetFilters, BudgetRead, BudgetUpdate
from app.schemas.common import PageParams
from app.services.budgets import BudgetService
from app.services.transactions import TransactionService
from tests.conftest import Book

JANUARY = date(2026, 1, 1)


@pytest.fixture
def budget(session: Session, book: Book) -> BudgetRead:
    data = BudgetCreate(category_id=book.food.id, month=JANUARY, limit_minor=1_000)
    return BudgetService(session).create(book.user_id, data)


def test_starts_empty(budget: BudgetRead) -> None:
    assert (budget.spent_minor, budget.remaining_minor, budget.is_over_budget) == (0, 1_000, False)


@pytest.mark.parametrize(
    ("spent", "remaining", "over"), [(999, 1, False), (1_000, 0, False), (1_001, -1, True)]
)
def test_over_budget_boundary(
    session: Session, book: Book, budget: BudgetRead, spent: int, remaining: int, over: bool
) -> None:
    TransactionService(session).create(book.user_id, book.spend("2026-01-15", spent, book.food))
    result = BudgetService(session).get(book.user_id, budget.id)
    assert (result.spent_minor, result.remaining_minor, result.is_over_budget) == (
        spent,
        remaining,
        over,
    )


def test_only_matching_spending_counts(session: Session, book: Book, budget: BudgetRead) -> None:
    post = TransactionService(session).create
    post(book.user_id, book.spend("2026-01-01", 100, book.food))  # first day
    post(book.user_id, book.spend("2026-01-31", 200, book.food))  # last day
    post(book.user_id, book.spend("2025-12-31", 1, book.food))
    post(book.user_id, book.spend("2026-02-01", 2, book.food))
    post(book.user_id, book.spend("2026-01-10", 4, book.rent))
    post(book.user_id, book.spend("2026-01-10", 8))  # no category

    dollars = [
        Account(user_id=book.user_id, name=f"USD {kind}", type=kind, currency=Currency.USD)
        for kind in (AccountType.EXPENSE, AccountType.ASSET)
    ]
    session.add_all(dollars)
    session.commit()
    post(book.user_id, book.transfer("2026-01-10", 16, *dollars, book.food))

    other = Book(session, "eve@example.com")
    post(other.user_id, other.spend("2026-01-10", 32, other.food))

    assert BudgetService(session).get(book.user_id, budget.id).spent_minor == 300


def test_refund_reduces_spending(session: Session, book: Book, budget: BudgetRead) -> None:
    post = TransactionService(session).create
    post(book.user_id, book.spend("2026-01-10", 1_200, book.food))
    refund = book.transfer("2026-01-12", 500, book.bank, book.expense)
    refund.entries[1].category_id = book.food.id
    post(book.user_id, refund)
    result = BudgetService(session).get(book.user_id, budget.id)
    assert (result.spent_minor, result.is_over_budget) == (700, False)


def test_month_is_normalised_and_unique(session: Session, book: Book, budget: BudgetRead) -> None:
    data = BudgetCreate(category_id=book.food.id, month=date(2026, 1, 20), limit_minor=5)
    assert data.month == JANUARY
    with pytest.raises(ConflictError, match="already has a TRY budget for 2026-01"):
        BudgetService(session).create(book.user_id, data)


def test_income_category_is_rejected(session: Session, book: Book) -> None:
    data = BudgetCreate(category_id=book.salary.id, month=JANUARY, limit_minor=5)
    with pytest.raises(InvalidInputError, match="expense categories"):
        BudgetService(session).create(book.user_id, data)


def test_list_update_delete(session: Session, book: Book, budget: BudgetRead) -> None:
    service = BudgetService(session)
    TransactionService(session).create(book.user_id, book.spend("2026-01-15", 60, book.food))
    assert service.update(book.user_id, budget.id, BudgetUpdate(limit_minor=50)).is_over_budget

    def listed(**filters: object) -> list[int]:
        page = service.list_page(book.user_id, PageParams(), "category", BudgetFilters(**filters))
        return [item.spent_minor for item in page.items]

    assert listed(month=JANUARY, category_id=book.food.id, currency="TRY") == [60]
    assert listed(month=date(2026, 2, 1)) == []
    service.delete(book.user_id, budget.id)
    assert listed() == []


def test_copy_keeps_existing_budgets(session: Session, book: Book, budget: BudgetRead) -> None:
    service = BudgetService(session)
    february = date(2026, 2, 1)
    service.create(
        book.user_id, BudgetCreate(category_id=book.rent.id, month=JANUARY, limit_minor=9)
    )
    service.create(
        book.user_id, BudgetCreate(category_id=book.rent.id, month=february, limit_minor=7)
    )
    copy = BudgetCopy(from_month=JANUARY, to_month=february)
    assert service.copy(book.user_id, copy) == 1
    assert service.copy(book.user_id, copy) == 0
    page = service.list_page(book.user_id, PageParams(), "category", BudgetFilters(month=february))
    assert [(item.category_name, item.limit_minor) for item in page.items] == [
        ("Food", 1_000),
        ("Rent", 7),
    ]
