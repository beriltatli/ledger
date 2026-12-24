import datetime as dt

from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from app.core.money import Currency
from app.core.text import fold
from app.models.account import Account
from app.models.base import Base, CreatedAtMixin, enum_column
from app.models.category import Category


class Transaction(CreatedAtMixin, Base):
    __tablename__ = "transactions"
    __table_args__ = (
        Index(None, "user_id", "date"),
        # Backstop for the recurring job: an occurrence can exist only once.
        UniqueConstraint("recurring_rule_id", "occurrence_date"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    date: Mapped[dt.date]
    description: Mapped[str] = mapped_column(String(255))
    # Folded copy of the description: SQL LOWER() cannot match "migros" with "MİGROS".
    description_search: Mapped[str] = mapped_column(String(255), server_default="")
    currency: Mapped[Currency] = mapped_column(enum_column(Currency, 3))
    recurring_rule_id: Mapped[int | None] = mapped_column(
        ForeignKey("recurring_rules.id", ondelete="SET NULL")
    )
    occurrence_date: Mapped[dt.date | None]
    import_fingerprint: Mapped[str | None] = mapped_column(String(64), index=True)

    entries: Mapped[list["Entry"]] = relationship(
        back_populates="transaction",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="Entry.id",
    )

    @validates("description")
    def _fold_description(self, _key: str, value: str) -> str:
        self.description_search = fold(value)
        return value


class Entry(Base):
    """One leg of a transaction: a positive amount on exactly one side."""

    __tablename__ = "entries"
    __table_args__ = (
        CheckConstraint(
            "(debit_minor > 0 AND credit_minor = 0) OR (debit_minor = 0 AND credit_minor > 0)",
            name="exactly_one_side",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    transaction_id: Mapped[int] = mapped_column(
        ForeignKey("transactions.id", ondelete="CASCADE"), index=True
    )
    account_id: Mapped[int] = mapped_column(
        ForeignKey("accounts.id", ondelete="RESTRICT"), index=True
    )
    category_id: Mapped[int | None] = mapped_column(
        ForeignKey("categories.id", ondelete="RESTRICT"), index=True
    )
    debit_minor: Mapped[int] = mapped_column(BigInteger, default=0)
    credit_minor: Mapped[int] = mapped_column(BigInteger, default=0)

    transaction: Mapped[Transaction] = relationship(back_populates="entries")
    account: Mapped[Account] = relationship()
    category: Mapped[Category | None] = relationship()
