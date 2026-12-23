from datetime import date
from typing import Literal

from fastapi import APIRouter, status

from app.api.deps import CurrentUser, PageDep, RecurringServiceDep
from app.schemas.common import Page
from app.schemas.recurring import (
    RecurringRuleCreate,
    RecurringRuleRead,
    RecurringRuleUpdate,
    RecurringRunResult,
)

router = APIRouter(prefix="/recurring", tags=["recurring"])

Sort = Literal["description", "-description", "start_date", "-start_date", "amount", "-amount"]


@router.get("")
def list_rules(
    user: CurrentUser, service: RecurringServiceDep, params: PageDep, sort: Sort = "description"
) -> Page[RecurringRuleRead]:
    return service.list_page(user.id, params, sort)


@router.post("", status_code=status.HTTP_201_CREATED)
def create_rule(
    data: RecurringRuleCreate, user: CurrentUser, service: RecurringServiceDep
) -> RecurringRuleRead:
    return service.create(user.id, data)


@router.post("/run")
def run_job(
    user: CurrentUser, service: RecurringServiceDep, as_of: date | None = None
) -> RecurringRunResult:
    """Generate all due transactions. Idempotent: safe to call from cron as often as you like."""
    return service.run(user.id, as_of)


@router.get("/{rule_id}")
def get_rule(rule_id: int, user: CurrentUser, service: RecurringServiceDep) -> RecurringRuleRead:
    return service.get(user.id, rule_id)


@router.patch("/{rule_id}")
def update_rule(
    rule_id: int, data: RecurringRuleUpdate, user: CurrentUser, service: RecurringServiceDep
) -> RecurringRuleRead:
    return service.update(user.id, rule_id, data)


@router.delete("/{rule_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_rule(rule_id: int, user: CurrentUser, service: RecurringServiceDep) -> None:
    """Delete the rule and keep the transactions it generated."""
    service.delete(user.id, rule_id)
