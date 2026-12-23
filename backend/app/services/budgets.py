from datetime import date

from sqlalchemy.orm import Session

from app.core.dates import month_end
from app.core.errors import ConflictError, InvalidInputError
from app.core.money import Currency
from app.models import Budget, CategoryKind
from app.repositories.budgets import BudgetRepository
from app.repositories.categories import CategoryRepository
from app.repositories.reports import ReportRepository
from app.schemas.budget import BudgetCopy, BudgetCreate, BudgetFilters, BudgetRead, BudgetUpdate
from app.schemas.common import Page, PageParams


class BudgetService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.budgets = BudgetRepository(session)
        self.categories = CategoryRepository(session)
        self.reports = ReportRepository(session)

    def list_page(
        self, user_id: int, params: PageParams, sort: str, filters: BudgetFilters
    ) -> Page[BudgetRead]:
        items, total = self.budgets.list_page(user_id, params, sort, filters)
        periods = {(item.month, item.currency) for item in items}
        spent = {period: self._spending(user_id, *period) for period in periods}
        return Page(
            items=[
                _to_read(item, spent[item.month, item.currency].get(item.category_id, 0))
                for item in items
            ],
            total=total,
            page=params.page,
            page_size=params.page_size,
        )

    def get(self, user_id: int, budget_id: int) -> BudgetRead:
        budget = self.budgets.get(user_id, budget_id)
        spending = self._spending(user_id, budget.month, budget.currency)
        return _to_read(budget, spending.get(budget.category_id, 0))

    def create(self, user_id: int, data: BudgetCreate) -> BudgetRead:
        category = self.categories.get(user_id, data.category_id)
        if category.kind != CategoryKind.EXPENSE:
            raise InvalidInputError("Budgets can only be set on expense categories")
        if self.budgets.find(user_id, category.id, data.month, data.currency):
            raise ConflictError(
                f"'{category.name}' already has a {data.currency} budget for {data.month:%Y-%m}"
            )
        budget = self.budgets.add(Budget(user_id=user_id, **data.model_dump()))
        self.session.commit()
        return self.get(user_id, budget.id)

    def update(self, user_id: int, budget_id: int, data: BudgetUpdate) -> BudgetRead:
        self.budgets.get(user_id, budget_id).limit_minor = data.limit_minor
        self.session.commit()
        return self.get(user_id, budget_id)

    def delete(self, user_id: int, budget_id: int) -> None:
        self.budgets.delete(self.budgets.get(user_id, budget_id))
        self.session.commit()

    def copy(self, user_id: int, data: BudgetCopy) -> int:
        """Copy one month's limits to another, keeping budgets that already exist there."""
        existing = {
            (budget.category_id, budget.currency)
            for budget in self.budgets.for_month(user_id, data.to_month)
        }
        created = 0
        for source in self.budgets.for_month(user_id, data.from_month):
            if (source.category_id, source.currency) in existing:
                continue
            self.budgets.add(
                Budget(
                    user_id=user_id,
                    category_id=source.category_id,
                    month=data.to_month,
                    currency=source.currency,
                    limit_minor=source.limit_minor,
                )
            )
            created += 1
        self.session.commit()
        return created

    def _spending(self, user_id: int, month: date, currency: Currency) -> dict[int | None, int]:
        rows = self.reports.spending_by_category(user_id, currency, month, month_end(month))
        return {category_id: int(amount) for category_id, _name, amount in rows}


def _to_read(budget: Budget, spent: int) -> BudgetRead:
    return BudgetRead(
        id=budget.id,
        category_id=budget.category_id,
        category_name=budget.category.name,
        month=budget.month,
        currency=budget.currency,
        limit_minor=budget.limit_minor,
        spent_minor=spent,
        remaining_minor=budget.limit_minor - spent,
        is_over_budget=spent > budget.limit_minor,
    )
