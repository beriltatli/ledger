from datetime import date

from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.money import Currency
from app.models.base import Base, CreatedAtMixin, enum_column
from app.models.category import Category


class Budget(CreatedAtMixin, Base):
    __tablename__ = "budgets"
    __table_args__ = (
        UniqueConstraint("user_id", "category_id", "month", "currency"),
        CheckConstraint("limit_minor > 0", name="limit_positive"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id", ondelete="RESTRICT"))
    month: Mapped[date]
    currency: Mapped[Currency] = mapped_column(enum_column(Currency, 3), default=Currency.TRY)
    limit_minor: Mapped[int] = mapped_column(BigInteger)

    category: Mapped[Category] = relationship()
