from sqlalchemy.orm import Session

from app.core.errors import ConflictError
from app.models import Category, CategoryKind
from app.repositories.categories import CategoryRepository
from app.schemas.category import CategoryCreate, CategoryRead, CategoryUpdate
from app.schemas.common import Page, PageParams


class CategoryService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.categories = CategoryRepository(session)

    def list_page(
        self,
        user_id: int,
        params: PageParams,
        sort: str = "name",
        kind: CategoryKind | None = None,
    ) -> Page[CategoryRead]:
        items, total = self.categories.list_page(user_id, params, sort, kind)
        return Page(
            items=[CategoryRead.model_validate(item) for item in items],
            total=total,
            page=params.page,
            page_size=params.page_size,
        )

    def get(self, user_id: int, category_id: int) -> CategoryRead:
        return CategoryRead.model_validate(self.categories.get(user_id, category_id))

    def create(self, user_id: int, data: CategoryCreate) -> CategoryRead:
        self._require_free_name(user_id, data.kind, data.name)
        category = self.categories.add(Category(user_id=user_id, name=data.name, kind=data.kind))
        self.session.commit()
        return CategoryRead.model_validate(category)

    def update(self, user_id: int, category_id: int, data: CategoryUpdate) -> CategoryRead:
        category = self.categories.get(user_id, category_id)
        if data.name != category.name:
            self._require_free_name(user_id, category.kind, data.name)
            category.name = data.name
            self.session.commit()
        return CategoryRead.model_validate(category)

    def delete(self, user_id: int, category_id: int) -> None:
        category = self.categories.get(user_id, category_id)
        if self.categories.is_used(category.id):
            raise ConflictError(
                f"'{category.name}' is used by transactions, budgets or recurring rules"
            )
        self.categories.delete(category)
        self.session.commit()

    def _require_free_name(self, user_id: int, kind: CategoryKind, name: str) -> None:
        if self.categories.find(user_id, kind, name):
            raise ConflictError(f"You already have an {kind} category named '{name}'")
