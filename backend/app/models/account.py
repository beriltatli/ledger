from enum import StrEnum

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.money import Currency
from app.models.base import Base, CreatedAtMixin, enum_column


class AccountType(StrEnum):
    ASSET = "asset"
    LIABILITY = "liability"
    INCOME = "income"
    EXPENSE = "expense"
    EQUITY = "equity"

    @property
    def is_debit_normal(self) -> bool:
        """Debits increase assets and expenses; credits increase everything else."""
        return self in (AccountType.ASSET, AccountType.EXPENSE)


class Account(CreatedAtMixin, Base):
    __tablename__ = "accounts"
    __table_args__ = (UniqueConstraint("user_id", "name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(100))
    type: Mapped[AccountType] = mapped_column(enum_column(AccountType))
    currency: Mapped[Currency] = mapped_column(enum_column(Currency, 3), default=Currency.TRY)
    is_archived: Mapped[bool] = mapped_column(default=False)
