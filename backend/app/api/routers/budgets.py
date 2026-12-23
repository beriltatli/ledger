from typing import Annotated, Literal

from fastapi import APIRouter, Depends, status

from app.api.deps import BudgetServiceDep, CurrentUser, PageDep
from app.schemas.budget import BudgetCopy, BudgetCreate, BudgetFilters, BudgetRead, BudgetUpdate
from app.schemas.common import Page

router = APIRouter(prefix="/budgets", tags=["budgets"])


@router.get("")
def list_budgets(
    user: CurrentUser,
    service: BudgetServiceDep,
    params: PageDep,
    filters: Annotated[BudgetFilters, Depends()],
    sort: Literal["category", "-category", "month", "-month", "limit", "-limit"] = "category",
) -> Page[BudgetRead]:
    """Budgets with spending so far and an over-budget flag."""
    return service.list_page(user.id, params, sort, filters)


@router.post("", status_code=status.HTTP_201_CREATED)
def create_budget(data: BudgetCreate, user: CurrentUser, service: BudgetServiceDep) -> BudgetRead:
    return service.create(user.id, data)


@router.post("/copy")
def copy_budgets(data: BudgetCopy, user: CurrentUser, service: BudgetServiceDep) -> dict[str, int]:
    """Copy limits from one month to another. Existing budgets are left untouched."""
    return {"created": service.copy(user.id, data)}


@router.get("/{budget_id}")
def get_budget(budget_id: int, user: CurrentUser, service: BudgetServiceDep) -> BudgetRead:
    return service.get(user.id, budget_id)


@router.patch("/{budget_id}")
def update_budget(
    budget_id: int, data: BudgetUpdate, user: CurrentUser, service: BudgetServiceDep
) -> BudgetRead:
    return service.update(user.id, budget_id, data)


@router.delete("/{budget_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_budget(budget_id: int, user: CurrentUser, service: BudgetServiceDep) -> None:
    service.delete(user.id, budget_id)
