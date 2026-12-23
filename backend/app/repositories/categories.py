from collections.abc import Sequence

from sqlalchemy import select

from app.models import Budget, Category, CategoryKind, Entry, RecurringRule
from app.repositories.base import OwnedRepository
from app.schemas.common import PageParams


class CategoryRepository(OwnedRepository[Category]):
    model = Category
    label = "Category"

    def list_page(
        self,
        user_id: int,
        params: PageParams,
        sort: str = "name",
        kind: CategoryKind | None = None,
    ) -> tuple[Sequence[Category], int]:
        statement = self._owned(user_id)
        if kind:
            statement = statement.where(Category.kind == kind)
        return self._page(statement, params, sort, {"name": Category.name, "kind": Category.kind})

    def find(self, user_id: int, kind: CategoryKind, name: str) -> Category | None:
        return self.session.scalar(
            self._owned(user_id).where(Category.kind == kind, Category.name == name)
        )

    def is_used(self, category_id: int) -> bool:
        return any(
            self.session.scalar(select(model.id).where(model.category_id == category_id).limit(1))
            for model in (Entry, Budget, RecurringRule)
        )
