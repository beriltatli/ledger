from collections.abc import Sequence
from datetime import date

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import joinedload, selectinload

from app.core.text import fold
from app.models import Entry, Transaction
from app.repositories.base import OwnedRepository
from app.schemas.common import PageParams
from app.schemas.transaction import TransactionFilters

_WITH_ENTRIES = (
    selectinload(Transaction.entries).options(
        joinedload(Entry.account), joinedload(Entry.category)
    ),
)


class TransactionRepository(OwnedRepository[Transaction]):
    model = Transaction
    label = "Transaction"

    def list_page(
        self, user_id: int, params: PageParams, sort: str, filters: TransactionFilters
    ) -> tuple[Sequence[Transaction], int]:
        amount = (
            select(func.sum(Entry.debit_minor))
            .where(Entry.transaction_id == Transaction.id)
            .correlate(Transaction)
            .scalar_subquery()
        )
        keys = {
            "date": Transaction.date,
            "description": Transaction.description,
            "created_at": Transaction.created_at,
            "amount": amount,
        }
        statement = self._filtered(user_id, filters).options(*_WITH_ENTRIES)
        return self._page(statement, params, sort, keys)

    def all_matching(self, user_id: int, filters: TransactionFilters) -> Sequence[Transaction]:
        statement = self._filtered(user_id, filters).options(*_WITH_ENTRIES)
        return self.session.scalars(statement.order_by(Transaction.date, Transaction.id)).all()

    def import_candidates(
        self, user_id: int, account_id: int, first: date, last: date
    ) -> Sequence[Transaction]:
        """Transactions on an account that an imported row could duplicate.

        Previously imported ones are included whatever their date, since the user may have
        edited it after importing.
        """
        statement = (
            self._owned(user_id)
            .where(Transaction.entries.any(Entry.account_id == account_id))
            .where(
                or_(
                    Transaction.date.between(first, last),
                    Transaction.import_fingerprint.is_not(None),
                )
            )
            .options(selectinload(Transaction.entries))
        )
        return self.session.scalars(statement).all()

    def _filtered(self, user_id: int, filters: TransactionFilters) -> Select[Transaction]:
        statement = self._owned(user_id)
        if filters.date_from:
            statement = statement.where(Transaction.date >= filters.date_from)
        if filters.date_to:
            statement = statement.where(Transaction.date <= filters.date_to)
        if filters.account_id is not None:
            statement = statement.where(
                Transaction.entries.any(Entry.account_id == filters.account_id)
            )
        if filters.category_id is not None:
            statement = statement.where(
                Transaction.entries.any(Entry.category_id == filters.category_id)
            )
        if filters.search:
            statement = statement.where(
                Transaction.description_search.contains(fold(filters.search), autoescape=True)
            )
        return statement
