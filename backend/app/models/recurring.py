from datetime import date
from enum import StrEnum

from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, enum_column


class Frequency(StrEnum):
    WEEKLY = "weekly"
    MONTHLY = "monthly"


class RecurringRule(CreatedAtMixin, Base):
    """A two-legged transaction template that repeats weekly or monthly."""

    __tablename__ = "recurring_rules"
    __table_args__ = (
        CheckConstraint("amount_minor > 0", name="amount_positive"),
        CheckConstraint("debit_account_id <> credit_account_id", name="distinct_accounts"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    description: Mapped[str] = mapped_column(String(255))
    frequency: Mapped[Frequency] = mapped_column(enum_column(Frequency))
    amount_minor: Mapped[int] = mapped_column(BigInteger)
    debit_account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id", ondelete="RESTRICT"))
    credit_account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id", ondelete="RESTRICT"))
    category_id: Mapped[int | None] = mapped_column(
        ForeignKey("categories.id", ondelete="RESTRICT")
    )
    start_date: Mapped[date]
    end_date: Mapped[date | None]
    is_active: Mapped[bool] = mapped_column(default=True)
    # Everything up to this date is settled. Deleting a generated transaction is therefore final.
    generated_through: Mapped[date | None]
