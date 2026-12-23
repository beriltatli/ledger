"""Shared persistence for models that belong to a user."""

from collections.abc import Mapping, Sequence
from typing import Any, ClassVar, Generic, Protocol, TypeVar

from sqlalchemy import Select, SQLColumnExpression, func, select
from sqlalchemy.orm import Mapped, Session

from app.core.errors import NotFoundError
from app.schemas.common import PageParams


class Owned(Protocol):
    id: Mapped[int]
    user_id: Mapped[int]


ModelT = TypeVar("ModelT", bound=Owned)
SortKey = SQLColumnExpression[Any]


class OwnedRepository(Generic[ModelT]):
    """Every read is scoped to an owner: another user's row looks like a missing row."""

    model: type[ModelT]
    label: ClassVar[str]

    def __init__(self, session: Session) -> None:
        self.session = session

    def get(self, user_id: int, item_id: int) -> ModelT:
        item = self.session.get(self.model, item_id)
        if item is None or item.user_id != user_id:
            raise NotFoundError(self.label, item_id)
        return item

    def add(self, item: ModelT) -> ModelT:
        self.session.add(item)
        self.session.flush()
        return item

    def delete(self, item: ModelT) -> None:
        self.session.delete(item)
        self.session.flush()

    def _owned(self, user_id: int) -> Select[ModelT]:
        return select(self.model).where(self.model.user_id == user_id)

    def _page(
        self,
        statement: Select[ModelT],
        params: PageParams,
        sort: str,
        sort_keys: Mapping[str, SortKey],
    ) -> tuple[Sequence[ModelT], int]:
        total = self.session.scalar(select(func.count()).select_from(statement.subquery())) or 0
        key = sort_keys[sort.removeprefix("-")]
        descending = sort.startswith("-")
        # The id makes the order total, so pages never overlap.
        tie_break = self.model.id.desc() if descending else self.model.id.asc()
        ordered = statement.order_by(key.desc() if descending else key.asc(), tie_break)
        items = self.session.scalars(ordered.limit(params.page_size).offset(params.offset)).all()
        return items, total
