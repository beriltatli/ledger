from typing import Literal

from fastapi import APIRouter, status

from app.api.deps import CategoryServiceDep, CurrentUser, PageDep
from app.models import CategoryKind
from app.schemas.category import CategoryCreate, CategoryRead, CategoryUpdate
from app.schemas.common import Page

router = APIRouter(prefix="/categories", tags=["categories"])


@router.get("")
def list_categories(
    user: CurrentUser,
    service: CategoryServiceDep,
    params: PageDep,
    sort: Literal["name", "-name", "kind", "-kind"] = "name",
    kind: CategoryKind | None = None,
) -> Page[CategoryRead]:
    return service.list_page(user.id, params, sort, kind)


@router.post("", status_code=status.HTTP_201_CREATED)
def create_category(
    data: CategoryCreate, user: CurrentUser, service: CategoryServiceDep
) -> CategoryRead:
    return service.create(user.id, data)


@router.get("/{category_id}")
def get_category(category_id: int, user: CurrentUser, service: CategoryServiceDep) -> CategoryRead:
    return service.get(user.id, category_id)


@router.patch("/{category_id}")
def update_category(
    category_id: int, data: CategoryUpdate, user: CurrentUser, service: CategoryServiceDep
) -> CategoryRead:
    return service.update(user.id, category_id, data)


@router.delete("/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_category(category_id: int, user: CurrentUser, service: CategoryServiceDep) -> None:
    service.delete(user.id, category_id)
