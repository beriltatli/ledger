from collections.abc import Sequence
from datetime import date

from sqlalchemy.orm import joinedload

from app.core.money import Currency
from app.models import Budget, Category
from app.repositories.base import OwnedRepository
from app.schemas.budget import BudgetFilters
from app.schemas.common import PageParams


class BudgetRepository(OwnedRepository[Budget]):
    model = Budget
    label = "Budget"

    def list_page(
        self, user_id: int, params: PageParams, sort: str, filters: BudgetFilters
    ) -> tuple[Sequence[Budget], int]:
        statement = self._owned(user_id).join(Budget.category).options(joinedload(Budget.category))
        if filters.month:
            statement = statement.where(Budget.month == filters.month)
        if filters.category_id is not None:
            statement = statement.where(Budget.category_id == filters.category_id)
        if filters.currency:
            statement = statement.where(Budget.currency == filters.currency)
        keys = {"category": Category.name, "month": Budget.month, "limit": Budget.limit_minor}
        return self._page(statement, params, sort, keys)

    def for_month(self, user_id: int, month: date) -> Sequence[Budget]:
        return self.session.scalars(self._owned(user_id).where(Budget.month == month)).all()

    def find(
        self, user_id: int, category_id: int, month: date, currency: Currency
    ) -> Budget | None:
        return self.session.scalar(
            self._owned(user_id).where(
                Budget.category_id == category_id,
                Budget.month == month,
                Budget.currency == currency,
            )
        )
