from datetime import date, timedelta

import pytest
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, InvalidInputError
from app.models import Transaction
from app.schemas.recurring import RecurringRuleCreate, RecurringRuleRead, RecurringRuleUpdate
from app.services.accounts import AccountService
from app.services.recurring import RecurringService
from app.services.transactions import TransactionService
from tests.conftest import Book


def create(session: Session, book: Book, **overrides: object) -> RecurringRuleRead:
    fields = {
        "description": "Rent",
        "frequency": "monthly",
        "amount_minor": 1_000,
        "debit_account_id": book.expense.id,
        "credit_account_id": book.bank.id,
        "category_id": book.rent.id,
        "start_date": date(2026, 1, 31),
    } | overrides
    return RecurringService(session).create(book.user_id, RecurringRuleCreate(**fields))


def dates(session: Session) -> list[date]:
    return list(session.scalars(select(Transaction.date).order_by(Transaction.date)))


def test_monthly_clamps_without_drifting(session: Session, book: Book) -> None:
    create(session, book)
    RecurringService(session).run(book.user_id, date(2026, 4, 30))
    assert dates(session) == [
        date(2026, 1, 31),
        date(2026, 2, 28),
        date(2026, 3, 31),
        date(2026, 4, 30),
    ]


def test_weekly_respects_end_date(session: Session, book: Book) -> None:
    create(
        session,
        book,
        frequency="weekly",
        start_date=date(2026, 1, 5),
        end_date=date(2026, 1, 19),
    )
    RecurringService(session).run(book.user_id, date(2026, 3, 1))
    assert dates(session) == [date(2026, 1, 5), date(2026, 1, 12), date(2026, 1, 19)]


def test_run_is_idempotent(session: Session, book: Book) -> None:
    rule = create(session, book)
    service = RecurringService(session)
    first = service.run(book.user_id, date(2026, 2, 28))
    assert len(first.created_transaction_ids) == 2
    assert service.run(book.user_id, date(2026, 2, 28)).created_transaction_ids == []
    # An earlier date afterwards does not rewind the rule.
    assert service.run(book.user_id, date(2026, 1, 31)).created_transaction_ids == []
    assert service.get(book.user_id, rule.id).next_date == date(2026, 3, 31)
    assert len(service.run(book.user_id, date(2026, 3, 31)).created_transaction_ids) == 1


def test_deleted_occurrence_is_not_resurrected(session: Session, book: Book) -> None:
    create(session, book)
    service = RecurringService(session)
    created = service.run(book.user_id, date(2026, 1, 31)).created_transaction_ids
    TransactionService(session).delete(book.user_id, created[0])
    assert service.run(book.user_id, date(2026, 1, 31)).created_transaction_ids == []


def test_category_goes_on_the_matching_leg(session: Session, book: Book) -> None:
    create(
        session,
        book,
        debit_account_id=book.bank.id,
        credit_account_id=book.income.id,
        category_id=book.salary.id,
    )
    created = RecurringService(session).run(book.user_id, date(2026, 1, 31))
    result = TransactionService(session).get(book.user_id, created.created_transaction_ids[0])
    assert [entry.category_name for entry in result.entries] == [None, "Salary"]


def test_broken_rule_is_reported_and_does_not_block_others(session: Session, book: Book) -> None:
    broken = create(session, book, credit_account_id=book.card.id)
    create(session, book)
    book.card.is_archived = True
    session.commit()
    result = RecurringService(session).run(book.user_id, date(2026, 1, 31))
    assert len(result.created_transaction_ids) == 1
    assert [(item.rule_id, item.reason) for item in result.skipped] == [
        (broken.id, "Account 'Card' is archived")
    ]


def test_pause_skips_missed_occurrences(session: Session, book: Book) -> None:
    today = date.today()
    rule = create(session, book, frequency="weekly", start_date=today - timedelta(weeks=3))
    service = RecurringService(session)
    paused = service.update(book.user_id, rule.id, RecurringRuleUpdate(is_active=False))
    assert paused.next_date is None
    assert service.run(book.user_id).created_transaction_ids == []
    resumed = service.update(book.user_id, rule.id, RecurringRuleUpdate(is_active=True))
    assert resumed.next_date == today
    assert len(service.run(book.user_id).created_transaction_ids) == 1


def test_update_applies_to_future_occurrences(session: Session, book: Book) -> None:
    rule = create(session, book, end_date=date(2026, 12, 31))
    service = RecurringService(session)
    service.run(book.user_id, date(2026, 1, 31))
    changed = service.update(
        book.user_id, rule.id, RecurringRuleUpdate(amount_minor=2_000, end_date=None)
    )
    assert changed.end_date is None
    service.run(book.user_id, date(2026, 2, 28))
    amounts = [t.entries[0].debit_minor for t in session.scalars(select(Transaction))]
    assert sorted(amounts) == [1_000, 2_000]


def test_validation(session: Session, book: Book) -> None:
    with pytest.raises(ValidationError, match="must be different"):
        create(session, book, credit_account_id=book.expense.id)
    with pytest.raises(ValidationError, match="end_date"):
        create(session, book, end_date=date(2026, 1, 1))
    with pytest.raises(InvalidInputError, match="cannot be used"):
        create(session, book, category_id=book.salary.id)
    with pytest.raises(InvalidInputError, match="last 10 years"):
        create(session, book, start_date=date(206, 1, 5))
    rule = create(session, book)
    service = RecurringService(session)
    with pytest.raises(InvalidInputError, match="end_date"):
        service.update(book.user_id, rule.id, RecurringRuleUpdate(end_date=date(2025, 1, 1)))
    with pytest.raises(InvalidInputError, match="future"):
        service.run(book.user_id, date.today() + timedelta(days=1))


def test_deleting_a_rule_keeps_its_transactions(session: Session, book: Book) -> None:
    rule = create(session, book, credit_account_id=book.card.id)
    with pytest.raises(ConflictError, match="recurring"):
        AccountService(session).delete(book.user_id, book.card.id)
    service = RecurringService(session)
    service.run(book.user_id, date(2026, 1, 31))
    service.delete(book.user_id, rule.id)
    session.expire_all()
    assert [t.recurring_rule_id for t in session.scalars(select(Transaction))] == [None]
