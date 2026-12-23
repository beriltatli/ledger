from datetime import date

from sqlalchemy.orm import Session

from app.core.errors import ConflictError
from app.core.money import Currency
from app.models import Account, AccountType
from app.repositories.accounts import AccountRepository
from app.schemas.account import AccountCreate, AccountRead, AccountUpdate
from app.schemas.common import Page, PageParams
from app.schemas.transaction import EntryCreate, TransactionCreate
from app.services.transactions import TransactionService


class AccountService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.accounts = AccountRepository(session)
        self.transactions = TransactionService(session)

    def list_page(
        self,
        user_id: int,
        params: PageParams,
        sort: str = "name",
        account_type: AccountType | None = None,
        currency: Currency | None = None,
        include_archived: bool = False,
    ) -> Page[AccountRead]:
        items, total = self.accounts.list_page(
            user_id, params, sort, account_type, currency, include_archived
        )
        net = self.accounts.net_debits(account.id for account in items)
        return Page(
            items=[_to_read(account, net.get(account.id, 0)) for account in items],
            total=total,
            page=params.page,
            page_size=params.page_size,
        )

    def get(self, user_id: int, account_id: int) -> AccountRead:
        account = self.accounts.get(user_id, account_id)
        return _to_read(account, self.accounts.net_debits([account.id]).get(account.id, 0))

    def create(self, user_id: int, data: AccountCreate) -> AccountRead:
        self._require_free_name(user_id, data.name)
        account = self.accounts.add(
            Account(user_id=user_id, name=data.name, type=data.type, currency=data.currency)
        )
        if data.opening_balance_minor:
            self._post_opening_balance(
                user_id, account, data.opening_balance_minor, data.opening_date or date.today()
            )
        self.session.commit()
        return self.get(user_id, account.id)

    def update(self, user_id: int, account_id: int, data: AccountUpdate) -> AccountRead:
        account = self.accounts.get(user_id, account_id)
        changes = data.model_dump(exclude_unset=True, exclude_none=True)
        if changes.get("name", account.name) != account.name:
            self._require_free_name(user_id, changes["name"])
        for field in ("type", "currency"):
            if changes.get(field, getattr(account, field)) != getattr(account, field) and (
                self.accounts.has_entries(account.id)
                or self.accounts.has_recurring_rules(account.id)
            ):
                raise ConflictError(f"The {field} of an account in use cannot be changed")
        for field, value in changes.items():
            setattr(account, field, value)
        self.session.commit()
        return self.get(user_id, account_id)

    def delete(self, user_id: int, account_id: int) -> None:
        account = self.accounts.get(user_id, account_id)
        if self.accounts.has_entries(account.id):
            raise ConflictError(f"'{account.name}' has transactions; archive it instead")
        if self.accounts.has_recurring_rules(account.id):
            raise ConflictError(f"'{account.name}' is used by a recurring transaction")
        self.accounts.delete(account)
        self.session.commit()

    def _require_free_name(self, user_id: int, name: str) -> None:
        if self.accounts.find_by_name(user_id, name):
            raise ConflictError(f"You already have an account named '{name}'")

    def _post_opening_balance(
        self, user_id: int, account: Account, amount: int, opening_date: date
    ) -> None:
        equity = self._opening_balances_account(user_id, account.currency)
        increases_debit = account.type.is_debit_normal == (amount > 0)
        debit, credit = (account, equity) if increases_debit else (equity, account)
        self.transactions.post(
            user_id,
            TransactionCreate(
                date=opening_date,
                description=f"Opening balance: {account.name}",
                entries=[
                    EntryCreate(account_id=debit.id, debit_minor=abs(amount)),
                    EntryCreate(account_id=credit.id, credit_minor=abs(amount)),
                ],
            ),
        )

    def _opening_balances_account(self, user_id: int, currency: Currency) -> Account:
        name = "Opening Balances"
        if currency != Currency.TRY:
            name += f" ({currency})"
        existing = self.accounts.find_by_name(user_id, name)
        if existing is None:
            return self.accounts.add(
                Account(user_id=user_id, name=name, type=AccountType.EQUITY, currency=currency)
            )
        if existing.type != AccountType.EQUITY or existing.currency != currency:
            raise ConflictError(f"'{name}' must be a {currency} equity account")
        existing.is_archived = False
        return existing


def _to_read(account: Account, net_debit: int) -> AccountRead:
    return AccountRead(
        id=account.id,
        name=account.name,
        type=account.type,
        currency=account.currency,
        is_archived=account.is_archived,
        balance_minor=net_debit if account.type.is_debit_normal else -net_debit,
    )
