from typing import Annotated

from app.models import CategoryKind
from app.schemas.common import InputModel, OrmModel, text


class CategoryCreate(InputModel):
    name: Annotated[str, text(60)]
    kind: CategoryKind


class CategoryUpdate(InputModel):
    """The kind is fixed: changing it would contradict entries already posted."""

    name: Annotated[str, text(60)]


class CategoryRead(OrmModel):
    id: int
    name: str
    kind: CategoryKind
