from collections.abc import Iterable, Sequence

from sqlalchemy import func, or_, select

from app.core.money import Currency
from app.models import Account, AccountType, Entry, RecurringRule
from app.repositories.base import OwnedRepository
from app.schemas.common import PageParams


class AccountRepository(OwnedRepository[Account]):
    model = Account
    label = "Account"

    def list_page(
        self,
        user_id: int,
        params: PageParams,
        sort: str = "name",
        account_type: AccountType | None = None,
        currency: Currency | None = None,
        include_archived: bool = False,
    ) -> tuple[Sequence[Account], int]:
        statement = self._owned(user_id)
        if account_type:
            statement = statement.where(Account.type == account_type)
        if currency:
            statement = statement.where(Account.currency == currency)
        if not include_archived:
            statement = statement.where(Account.is_archived.is_(False))
        keys = {"name": Account.name, "type": Account.type, "created_at": Account.created_at}
        return self._page(statement, params, sort, keys)

    def find_by_name(self, user_id: int, name: str) -> Account | None:
        return self.session.scalar(self._owned(user_id).where(Account.name == name))

    def lock(self, account: Account) -> None:
        """Serialise writers on one account (a no-op on SQLite, which locks the whole file)."""
        self.session.execute(select(Account.id).where(Account.id == account.id).with_for_update())

    def net_debits(self, account_ids: Iterable[int]) -> dict[int, int]:
        """Debits minus credits per account. Accounts without entries are absent."""
        rows = self.session.execute(
            select(Entry.account_id, func.sum(Entry.debit_minor - Entry.credit_minor))
            .where(Entry.account_id.in_(list(account_ids)))
            .group_by(Entry.account_id)
        )
        return {account_id: int(net) for account_id, net in rows}

    def has_entries(self, account_id: int) -> bool:
        return bool(
            self.session.scalar(select(Entry.id).where(Entry.account_id == account_id).limit(1))
        )

    def has_recurring_rules(self, account_id: int) -> bool:
        uses = or_(
            RecurringRule.debit_account_id == account_id,
            RecurringRule.credit_account_id == account_id,
        )
        return bool(self.session.scalar(select(RecurringRule.id).where(uses).limit(1)))
