"""The core promise: unbalanced transactions cannot exist. Checked in both layers."""

from datetime import date

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import InvalidInputError, NotFoundError, UnbalancedTransactionError
from app.core.money import Currency
from app.models import Account, AccountType, Entry, Transaction
from app.schemas.transaction import EntryCreate, TransactionCreate
from app.services.transactions import TransactionService
from tests.conftest import Book


def make(book: Book, *entries: Entry) -> Transaction:
    return Transaction(
        user_id=book.user_id,
        date=date(2026, 1, 1),
        description="Written behind the service's back",
        currency=Currency.TRY,
        entries=list(entries),
    )


def count(session: Session) -> int:
    return session.scalar(select(func.count()).select_from(Transaction)) or 0


class TestServiceLayer:
    def test_split_transaction_is_accepted(self, session: Session, book: Book) -> None:
        data = TransactionCreate(
            date="2026-01-05",
            description="Supermarket and rent",
            entries=[
                EntryCreate(account_id=book.expense.id, debit_minor=700, category_id=book.food.id),
                EntryCreate(account_id=book.expense.id, debit_minor=300, category_id=book.rent.id),
                EntryCreate(account_id=book.bank.id, credit_minor=1000),
            ],
        )
        result = TransactionService(session).create(book.user_id, data)
        assert result.amount_minor == 1000
        assert [entry.category_name for entry in result.entries] == ["Food", "Rent", None]

    def test_unbalanced_is_rejected_with_both_totals(self, session: Session, book: Book) -> None:
        data = book.spend("2026-01-05", 1000)
        data.entries[1].credit_minor = 999
        with pytest.raises(UnbalancedTransactionError, match=r"₺10,00 .* ₺9,99"):
            TransactionService(session).create(book.user_id, data)
        assert count(session) == 0

    @pytest.mark.parametrize("size", [0, 1])
    def test_fewer_than_two_entries(self, session: Session, book: Book, size: int) -> None:
        data = book.spend("2026-01-05", 1000)
        data.entries = data.entries[:size]
        with pytest.raises(UnbalancedTransactionError, match="at least two"):
            TransactionService(session).create(book.user_id, data)

    @pytest.mark.parametrize(("debit", "credit"), [(0, 0), (5, 5), (-5, 0), (0, -5)])
    def test_entry_has_exactly_one_positive_side(self, debit: int, credit: int) -> None:
        with pytest.raises(ValueError, match=r"entry|greater"):
            EntryCreate(account_id=1, debit_minor=debit, credit_minor=credit)

    def test_failed_update_leaves_the_original(self, session: Session, book: Book) -> None:
        service = TransactionService(session)
        original = service.create(book.user_id, book.spend("2026-01-05", 1000))
        bad = book.spend("2026-01-06", 2000)
        bad.entries[0].debit_minor = 1
        with pytest.raises(UnbalancedTransactionError):
            service.replace(book.user_id, original.id, bad)
        session.expire_all()
        assert service.get(book.user_id, original.id) == original

    def test_update_replaces_every_entry(self, session: Session, book: Book) -> None:
        service = TransactionService(session)
        original = service.create(book.user_id, book.spend("2026-01-05", 1000))
        updated = service.replace(book.user_id, original.id, book.earn("2026-01-06", 2500))
        assert updated.amount_minor == 2500
        assert session.scalar(select(func.count()).select_from(Entry)) == 2

    def test_currencies_cannot_be_mixed(self, session: Session, book: Book) -> None:
        dollars = Account(
            user_id=book.user_id, name="USD", type=AccountType.ASSET, currency=Currency.USD
        )
        session.add(dollars)
        session.commit()
        with pytest.raises(InvalidInputError, match="same currency, got TRY, USD"):
            TransactionService(session).create(
                book.user_id, book.transfer("2026-01-05", 100, dollars, book.bank)
            )

    def test_category_must_match_the_account_type(self, session: Session, book: Book) -> None:
        service = TransactionService(session)
        with pytest.raises(InvalidInputError, match="cannot be used"):
            service.create(book.user_id, book.spend("2026-01-05", 100, book.salary))
        with pytest.raises(InvalidInputError, match="cannot be used"):
            service.create(
                book.user_id, book.transfer("2026-01-05", 100, book.bank, book.card, book.food)
            )

    def test_archived_account_only_accepts_edits(self, session: Session, book: Book) -> None:
        service = TransactionService(session)
        existing = service.create(book.user_id, book.spend("2026-01-05", 100))
        book.bank.is_archived = True
        session.commit()
        with pytest.raises(InvalidInputError, match="archived"):
            service.create(book.user_id, book.spend("2026-01-05", 100))
        edited = service.replace(book.user_id, existing.id, book.spend("2026-01-05", 150))
        assert edited.amount_minor == 150

    def test_other_users_accounts_are_invisible(self, session: Session, book: Book) -> None:
        other = Book(session, "eve@example.com")
        with pytest.raises(NotFoundError):
            TransactionService(session).create(other.user_id, book.spend("2026-01-05", 100))


class TestDatabaseLayer:
    """These bypass the service on purpose. The database has to hold on its own."""

    def test_balanced_insert_commits(self, session: Session, book: Book) -> None:
        session.add(
            make(
                book,
                Entry(account_id=book.bank.id, debit_minor=500),
                Entry(account_id=book.income.id, credit_minor=500),
            )
        )
        session.commit()
        assert count(session) == 1

    def test_unbalanced_insert_fails_at_commit(self, session: Session, book: Book) -> None:
        session.add(
            make(
                book,
                Entry(account_id=book.bank.id, debit_minor=500),
                Entry(account_id=book.income.id, credit_minor=499),
            )
        )
        session.flush()  # deferred: a half-written transaction is fine until COMMIT
        with pytest.raises(IntegrityError):
            session.commit()
        session.rollback()
        assert count(session) == 0

    def test_single_entry_fails(self, session: Session, book: Book) -> None:
        session.add(make(book, Entry(account_id=book.bank.id, debit_minor=500)))
        with pytest.raises(IntegrityError):
            session.commit()

    @pytest.mark.parametrize(
        "statement",
        [
            "UPDATE entries SET debit_minor = debit_minor + 1 WHERE debit_minor > 0",
            "DELETE FROM entries WHERE credit_minor > 0",
        ],
    )
    def test_raw_sql_cannot_break_the_balance(
        self, session: Session, book: Book, statement: str
    ) -> None:
        TransactionService(session).create(book.user_id, book.spend("2026-01-05", 1000))
        session.execute(text(statement))
        with pytest.raises(IntegrityError):
            session.commit()
        session.rollback()
        total = session.execute(
            select(func.sum(Entry.debit_minor), func.sum(Entry.credit_minor))
        ).one()
        assert tuple(total) == (1000, 1000)

    def test_moving_an_entry_between_transactions_fails(self, session: Session, book: Book) -> None:
        service = TransactionService(session)
        first = service.create(book.user_id, book.spend("2026-01-05", 1000))
        second = service.create(book.user_id, book.spend("2026-01-05", 1000))
        session.execute(
            text("UPDATE entries SET transaction_id = :to WHERE id = :id"),
            {"to": second.id, "id": first.entries[0].id},
        )
        with pytest.raises(IntegrityError):
            session.commit()

    @pytest.mark.parametrize(("debit", "credit"), [(0, 0), (5, 5), (-5, 0)])
    def test_check_constraint_on_entry_sides(
        self, session: Session, book: Book, debit: int, credit: int
    ) -> None:
        session.add(
            make(book, Entry(account_id=book.bank.id, debit_minor=debit, credit_minor=credit))
        )
        with pytest.raises(IntegrityError):
            session.flush()

    def test_deleting_a_transaction_removes_its_entries(self, session: Session, book: Book) -> None:
        service = TransactionService(session)
        transaction = service.create(book.user_id, book.spend("2026-01-05", 1000))
        service.delete(book.user_id, transaction.id)
        assert session.scalar(select(func.count()).select_from(Entry)) == 0
