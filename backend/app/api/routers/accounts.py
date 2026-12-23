from typing import Literal

from fastapi import APIRouter, status

from app.api.deps import AccountServiceDep, CurrentUser, PageDep
from app.core.money import Currency
from app.models import AccountType
from app.schemas.account import AccountCreate, AccountRead, AccountUpdate
from app.schemas.common import Page

router = APIRouter(prefix="/accounts", tags=["accounts"])

Sort = Literal["name", "-name", "type", "-type", "created_at", "-created_at"]


@router.get("")
def list_accounts(
    user: CurrentUser,
    service: AccountServiceDep,
    params: PageDep,
    sort: Sort = "name",
    type: AccountType | None = None,
    currency: Currency | None = None,
    include_archived: bool = False,
) -> Page[AccountRead]:
    return service.list_page(user.id, params, sort, type, currency, include_archived)


@router.post("", status_code=status.HTTP_201_CREATED)
def create_account(
    data: AccountCreate, user: CurrentUser, service: AccountServiceDep
) -> AccountRead:
    return service.create(user.id, data)


@router.get("/{account_id}")
def get_account(account_id: int, user: CurrentUser, service: AccountServiceDep) -> AccountRead:
    return service.get(user.id, account_id)


@router.patch("/{account_id}")
def update_account(
    account_id: int, data: AccountUpdate, user: CurrentUser, service: AccountServiceDep
) -> AccountRead:
    return service.update(user.id, account_id, data)


@router.delete("/{account_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_account(account_id: int, user: CurrentUser, service: AccountServiceDep) -> None:
    """Only unused accounts can be deleted. Archive the others."""
    service.delete(user.id, account_id)
