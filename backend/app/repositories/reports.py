"""Aggregations over entries. All sums are debit minus credit."""

from collections.abc import Iterable, Sequence
from datetime import date

from sqlalchemy import Row, extract, func, select
from sqlalchemy.orm import Session

from app.core.money import Currency
from app.models import Account, AccountType, Category, Entry, Transaction

_NET_DEBIT = func.sum(Entry.debit_minor - Entry.credit_minor)


class ReportRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def monthly_net_debits(
        self,
        user_id: int,
        currency: Currency,
        types: Iterable[AccountType],
        first: date | None,
        last: date,
    ) -> dict[tuple[date, AccountType], int]:
        year, month = extract("year", Transaction.date), extract("month", Transaction.date)
        statement = (
            select(year, month, Account.type, _NET_DEBIT)
            .select_from(Entry)
            .join(Entry.transaction)
            .join(Entry.account)
            .where(
                Transaction.user_id == user_id,
                Transaction.currency == currency,
                Transaction.date <= last,
                Account.type.in_(list(types)),
            )
            .group_by(year, month, Account.type)
        )
        if first:
            statement = statement.where(Transaction.date >= first)
        return {
            (date(int(y), int(m), 1), account_type): int(net)
            for y, m, account_type, net in self.session.execute(statement)
        }

    def spending_by_category(
        self, user_id: int, currency: Currency, first: date, last: date
    ) -> Sequence[Row[int | None, str | None, int]]:
        """Net expense per category; the category is null for uncategorised spending."""
        statement = (
            select(Category.id, Category.name, _NET_DEBIT)
            .select_from(Entry)
            .join(Entry.transaction)
            .join(Entry.account)
            .outerjoin(Entry.category)
            .where(
                Transaction.user_id == user_id,
                Transaction.currency == currency,
                Transaction.date.between(first, last),
                Account.type == AccountType.EXPENSE,
            )
            .group_by(Category.id, Category.name)
        )
        return self.session.execute(statement).all()
