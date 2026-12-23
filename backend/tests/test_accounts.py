from datetime import date

import pytest
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core.errors import ConflictError
from app.core.money import Currency
from app.models import AccountType
from app.schemas.account import AccountCreate, AccountUpdate
from app.schemas.common import PageParams
from app.services.accounts import AccountService
from app.services.transactions import TransactionService
from tests.conftest import Book


def balances(session: Session, book: Book) -> dict[str, int]:
    page = AccountService(session).list_page(book.user_id, PageParams())
    return {account.name: account.balance_minor for account in page.items}


def test_balances_use_each_types_natural_direction(session: Session, book: Book) -> None:
    post = TransactionService(session).create
    post(book.user_id, book.earn("2026-01-01", 10_000))
    post(book.user_id, book.spend("2026-01-02", 3_000))
    post(book.user_id, book.transfer("2026-01-03", 500, book.expense, book.card))
    assert balances(session, book) == {
        "Bank": 7_000,
        "Card": 500,
        "Income": 10_000,
        "Expenses": 3_500,
        "Equity": 0,
    }


@pytest.mark.parametrize(
    ("kind", "amount"),
    [
        (AccountType.ASSET, 5_000),
        (AccountType.ASSET, -5_000),
        (AccountType.LIABILITY, 5_000),
        (AccountType.LIABILITY, -5_000),
    ],
)
def test_opening_balance(session: Session, book: Book, kind: AccountType, amount: int) -> None:
    data = AccountCreate(
        name="New", type=kind, opening_balance_minor=amount, opening_date=date(2026, 1, 1)
    )
    assert AccountService(session).create(book.user_id, data).balance_minor == amount
    # The other side is real equity, so the books still balance.
    expected = amount if kind == AccountType.ASSET else -amount
    assert balances(session, book)["Opening Balances"] == expected


def test_opening_balance_in_foreign_currency_gets_its_own_equity(
    session: Session, book: Book
) -> None:
    data = AccountCreate(
        name="Dollars", type="asset", currency=Currency.USD, opening_balance_minor=100
    )
    AccountService(session).create(book.user_id, data)
    assert balances(session, book)["Opening Balances (USD)"] == 100


def test_opening_balance_is_for_balance_sheet_accounts_only() -> None:
    with pytest.raises(ValidationError, match="Only asset and liability"):
        AccountCreate(name="X", type="income", opening_balance_minor=1)


def test_duplicate_name(session: Session, book: Book) -> None:
    service = AccountService(session)
    with pytest.raises(ConflictError, match="already have an account named 'Bank'"):
        service.create(book.user_id, AccountCreate(name="Bank", type="asset"))
    with pytest.raises(ConflictError):
        service.update(book.user_id, book.card.id, AccountUpdate(name="Bank"))


def test_account_in_use_is_protected(session: Session, book: Book) -> None:
    service = AccountService(session)
    TransactionService(session).create(book.user_id, book.earn("2026-01-01", 100))
    with pytest.raises(ConflictError, match="archive it"):
        service.delete(book.user_id, book.bank.id)
    with pytest.raises(ConflictError, match="type"):
        service.update(book.user_id, book.bank.id, AccountUpdate(type="liability"))
    with pytest.raises(ConflictError, match="currency"):
        service.update(book.user_id, book.bank.id, AccountUpdate(currency="USD"))
    renamed = service.update(
        book.user_id, book.bank.id, AccountUpdate(name="Main", is_archived=True)
    )
    assert (renamed.name, renamed.is_archived, renamed.balance_minor) == ("Main", True, 100)
    assert "Main" not in balances(session, book)


def test_unused_account_can_change_and_be_deleted(session: Session, book: Book) -> None:
    service = AccountService(session)
    changed = service.update(book.user_id, book.card.id, AccountUpdate(type="asset"))
    assert changed.type == AccountType.ASSET
    service.delete(book.user_id, book.card.id)
    assert "Card" not in balances(session, book)
