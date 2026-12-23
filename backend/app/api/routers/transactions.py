from typing import Annotated, Literal

from fastapi import APIRouter, Depends, status

from app.api.deps import CurrentUser, PageDep, TransactionServiceDep
from app.schemas.common import Page
from app.schemas.transaction import TransactionCreate, TransactionFilters, TransactionRead

router = APIRouter(prefix="/transactions", tags=["transactions"])

Sort = Literal[
    "date", "-date", "amount", "-amount", "description", "-description", "created_at", "-created_at"
]


@router.get("")
def list_transactions(
    user: CurrentUser,
    service: TransactionServiceDep,
    params: PageDep,
    filters: Annotated[TransactionFilters, Depends()],
    sort: Sort = "-date",
) -> Page[TransactionRead]:
    return service.list_page(user.id, params, sort, filters)


@router.post("", status_code=status.HTTP_201_CREATED)
def create_transaction(
    data: TransactionCreate, user: CurrentUser, service: TransactionServiceDep
) -> TransactionRead:
    """Post a transaction. Total debits must equal total credits."""
    return service.create(user.id, data)


@router.get("/{transaction_id}")
def get_transaction(
    transaction_id: int, user: CurrentUser, service: TransactionServiceDep
) -> TransactionRead:
    return service.get(user.id, transaction_id)


@router.put("/{transaction_id}")
def replace_transaction(
    transaction_id: int, data: TransactionCreate, user: CurrentUser, service: TransactionServiceDep
) -> TransactionRead:
    """Replace the whole transaction. A partial update could not be checked for balance."""
    return service.replace(user.id, transaction_id, data)


@router.delete("/{transaction_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_transaction(
    transaction_id: int, user: CurrentUser, service: TransactionServiceDep
) -> None:
    service.delete(user.id, transaction_id)
