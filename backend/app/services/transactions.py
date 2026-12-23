"""Posting transactions: the only code path that creates entries."""

from collections.abc import Sequence
from datetime import date

from sqlalchemy.orm import Session

from app.core.errors import InvalidInputError, UnbalancedTransactionError
from app.core.money import Currency, Money
from app.models import Account, AccountType, CategoryKind, Entry, Transaction
from app.repositories.accounts import AccountRepository
from app.repositories.categories import CategoryRepository
from app.repositories.transactions import TransactionRepository
from app.schemas.common import Page, PageParams
from app.schemas.transaction import (
    EntryCreate,
    EntryRead,
    TransactionCreate,
    TransactionFilters,
    TransactionRead,
)

_CATEGORY_KIND_FOR = {
    AccountType.INCOME: CategoryKind.INCOME,
    AccountType.EXPENSE: CategoryKind.EXPENSE,
}


class TransactionService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.transactions = TransactionRepository(session)
        self.accounts = AccountRepository(session)
        self.categories = CategoryRepository(session)

    def list_page(
        self, user_id: int, params: PageParams, sort: str, filters: TransactionFilters
    ) -> Page[TransactionRead]:
        items, total = self.transactions.list_page(user_id, params, sort, filters)
        return Page(
            items=[to_read(item) for item in items],
            total=total,
            page=params.page,
            page_size=params.page_size,
        )

    def get(self, user_id: int, transaction_id: int) -> TransactionRead:
        return to_read(self.transactions.get(user_id, transaction_id))

    def create(self, user_id: int, data: TransactionCreate) -> TransactionRead:
        transaction = self.post(user_id, data)
        self.session.commit()
        return to_read(transaction)

    def post(
        self,
        user_id: int,
        data: TransactionCreate,
        *,
        recurring_rule_id: int | None = None,
        occurrence_date: date | None = None,
        import_fingerprint: str | None = None,
    ) -> Transaction:
        """Validate and stage a transaction without committing, for use by other services."""
        currency = self.validate_entries(user_id, data.entries)
        return self.transactions.add(
            Transaction(
                user_id=user_id,
                date=data.date,
                description=data.description,
                currency=currency,
                recurring_rule_id=recurring_rule_id,
                occurrence_date=occurrence_date,
                import_fingerprint=import_fingerprint,
                entries=_build_entries(data.entries),
            )
        )

    def replace(
        self, user_id: int, transaction_id: int, data: TransactionCreate
    ) -> TransactionRead:
        """Full update. The old entries are removed and the new set is posted atomically."""
        transaction = self.transactions.get(user_id, transaction_id)
        already_used = {entry.account_id for entry in transaction.entries}
        currency = self.validate_entries(user_id, data.entries, allow_archived=already_used)
        transaction.date = data.date
        transaction.description = data.description
        transaction.currency = currency
        transaction.entries = _build_entries(data.entries)
        self.session.commit()
        return to_read(transaction)

    def delete(self, user_id: int, transaction_id: int) -> None:
        self.transactions.delete(self.transactions.get(user_id, transaction_id))
        self.session.commit()

    def validate_entries(
        self,
        user_id: int,
        entries: Sequence[EntryCreate],
        allow_archived: set[int] | None = None,
    ) -> Currency:
        """Check every double-entry rule and return the transaction's currency."""
        if len(entries) < 2:
            raise UnbalancedTransactionError("A transaction needs at least two entries")

        accounts = [self.accounts.get(user_id, entry.account_id) for entry in entries]
        currencies = {account.currency for account in accounts}
        if len(currencies) > 1:
            raise InvalidInputError(
                "All accounts in a transaction must use the same currency, "
                f"got {', '.join(sorted(currencies))}"
            )
        currency = currencies.pop()

        debits = Money(sum(entry.debit_minor for entry in entries), currency)
        credits = Money(sum(entry.credit_minor for entry in entries), currency)
        if debits != credits:
            raise UnbalancedTransactionError(
                f"Transaction is not balanced: debits are {debits} but credits are {credits}"
            )

        for entry, account in zip(entries, accounts, strict=True):
            if account.is_archived and account.id not in (allow_archived or set()):
                raise InvalidInputError(f"Account '{account.name}' is archived")
            self._validate_category(user_id, entry, account)
        return currency

    def _validate_category(self, user_id: int, entry: EntryCreate, account: Account) -> None:
        if entry.category_id is None:
            return
        category = self.categories.get(user_id, entry.category_id)
        if _CATEGORY_KIND_FOR.get(account.type) != category.kind:
            raise InvalidInputError(
                f"Category '{category.name}' ({category.kind}) cannot be used on "
                f"{account.type} account '{account.name}'"
            )


def _build_entries(entries: Sequence[EntryCreate]) -> list[Entry]:
    return [Entry(**entry.model_dump()) for entry in entries]


def to_read(transaction: Transaction) -> TransactionRead:
    return TransactionRead(
        id=transaction.id,
        date=transaction.date,
        description=transaction.description,
        currency=transaction.currency,
        amount_minor=sum(entry.debit_minor for entry in transaction.entries),
        recurring_rule_id=transaction.recurring_rule_id,
        entries=[
            EntryRead(
                id=entry.id,
                account_id=entry.account_id,
                account_name=entry.account.name,
                category_id=entry.category_id,
                category_name=entry.category.name if entry.category else None,
                debit_minor=entry.debit_minor,
                credit_minor=entry.credit_minor,
            )
            for entry in transaction.entries
        ],
    )
