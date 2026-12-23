from datetime import date
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Response

from app.api.deps import CurrentUser, ReportServiceDep
from app.core.money import Currency
from app.schemas.report import IncomeExpenseReport, NetWorthReport, SpendingReport
from app.schemas.transaction import TransactionFilters

router = APIRouter(prefix="/reports", tags=["reports"])

From = Annotated[date, Query(description="Start of the period (its month, for monthly reports)")]
To = Annotated[date, Query(description="End of the period (its month, for monthly reports)")]
CSV_RESPONSE: dict[int | str, dict[str, Any]] = {
    200: {"content": {"text/csv": {}}, "description": "CSV file"}
}


def _csv(content: str, filename: str) -> Response:
    # The BOM makes Excel read Turkish characters correctly.
    return Response(
        "\ufeff" + content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/income-expense")
def income_expense(
    user: CurrentUser,
    service: ReportServiceDep,
    date_from: From,
    date_to: To,
    currency: Currency = Currency.TRY,
) -> IncomeExpenseReport:
    return service.income_vs_expense(user.id, date_from, date_to, currency)


@router.get("/income-expense/export", response_class=Response, responses=CSV_RESPONSE)
def export_income_expense(
    user: CurrentUser,
    service: ReportServiceDep,
    date_from: From,
    date_to: To,
    currency: Currency = Currency.TRY,
) -> Response:
    content = service.income_vs_expense_csv(user.id, date_from, date_to, currency)
    return _csv(content, "income-expense.csv")


@router.get("/spending-by-category")
def spending_by_category(
    user: CurrentUser,
    service: ReportServiceDep,
    date_from: From,
    date_to: To,
    currency: Currency = Currency.TRY,
) -> SpendingReport:
    return service.spending_by_category(user.id, date_from, date_to, currency)


@router.get("/spending-by-category/export", response_class=Response, responses=CSV_RESPONSE)
def export_spending_by_category(
    user: CurrentUser,
    service: ReportServiceDep,
    date_from: From,
    date_to: To,
    currency: Currency = Currency.TRY,
) -> Response:
    content = service.spending_by_category_csv(user.id, date_from, date_to, currency)
    return _csv(content, "spending-by-category.csv")


@router.get("/net-worth")
def net_worth(
    user: CurrentUser,
    service: ReportServiceDep,
    date_from: From,
    date_to: To,
    currency: Currency = Currency.TRY,
) -> NetWorthReport:
    return service.net_worth(user.id, date_from, date_to, currency)


@router.get("/net-worth/export", response_class=Response, responses=CSV_RESPONSE)
def export_net_worth(
    user: CurrentUser,
    service: ReportServiceDep,
    date_from: From,
    date_to: To,
    currency: Currency = Currency.TRY,
) -> Response:
    content = service.net_worth_csv(user.id, date_from, date_to, currency)
    return _csv(content, "net-worth.csv")


@router.get("/transactions/export", response_class=Response, responses=CSV_RESPONSE)
def export_transactions(
    user: CurrentUser,
    service: ReportServiceDep,
    filters: Annotated[TransactionFilters, Depends()],
) -> Response:
    """Export transactions, one line per entry, using the same filters as the list."""
    return _csv(service.transactions_csv(user.id, filters), "transactions.csv")
